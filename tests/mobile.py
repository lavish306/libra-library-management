"""Run with python -m tests.mobile [--screenshots] and Playwright + Chrome installed."""

import os
import secrets
import sys
from tempfile import TemporaryDirectory
from threading import Thread
from unittest.mock import patch

from playwright.sync_api import sync_playwright
from werkzeug.serving import WSGIRequestHandler, make_server

from libra.app import create_app


class Quiet(WSGIRequestHandler):
    def log(self, *args, **kwargs):
        pass


def check(browser, folder, mode):
    with patch.dict(os.environ, LIBRA_HOST="127.0.0.1"):
        app = create_app(folder, mode)
    server = make_server("127.0.0.1", 0, app, request_handler=Quiet)
    Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_port}"
    page = browser.new_page()
    if "--online-covers" not in sys.argv:
        page.route("https://covers.openlibrary.org/**", lambda route: route.abort())
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    accept_dialogs = True
    page.on("dialog", lambda dialog: dialog.accept() if accept_dialogs else dialog.dismiss())
    page.set_default_timeout(15000)

    def visit(path, shot=None):
        response = page.goto(base + "/" + path)
        assert response.status == 200, (path, response.status)
        page.evaluate("document.fonts.ready")
        overflow = page.evaluate("""() => [...document.querySelectorAll('body,main,.scroll,form,.metrics,.graph,.panel,table,.canvas')]
            .filter(e=>e.clientWidth>0 && e.scrollWidth>e.clientWidth+2)
            .map(e=>[e.className,e.clientWidth,e.scrollWidth])""")
        assert not overflow, (mode, width, path, overflow)
        if shot and "--screenshots" in sys.argv:
            if "--online-covers" in sys.argv:
                page.evaluate(
                    """Promise.all([...document.images].filter(i=>i.getBoundingClientRect().top<innerHeight).map(i=>i.decode().catch(()=>{})))"""
                )
            page.screenshot(path=f"docs/{shot}.png", full_page=shot == "mobile", animations="disabled")

    def submit(label, **values):
        for key, value in values.items():
            page.locator(f'main [name="{key}"]:visible').fill(value)
        with page.expect_navigation():
            page.get_by_role("button", name=label, exact=True).first.click()

    try:
        if mode == "hosted-demo":
            for width in (360, 375, 390, 430, 768, 1024, 1440):
                page.set_viewport_size({"width": width, "height": 980})
                page.emulate_media(reduced_motion="reduce" if width == 360 else "no-preference")
                visit("", {390: "mobile", 768: "tablet", 1440: "dashboard"}.get(width))
                assert page.title() == "Dashboard · CGC Library · LIBRA 2.0"
                assert page.locator(".brand-label").text_content() == "LIBRA 2.0"
                assert page.locator(".institution strong").text_content() == "CGC Library"
                assert page.locator(".account summary").get_attribute("aria-label") == "Profile: Prachi, Librarian"
                assert page.locator(".notice.public").count() == 0
                assert page.locator("canvas").evaluate("c=>c.clientWidth>200 && c.height>0")
                assert page.locator("a[href='/environment']").count() == 0
                if width == 1440:
                    collapse = page.locator("#collapse-menu")
                    collapse.click()
                    assert collapse.get_attribute("aria-expanded") == "false"
                    assert page.locator("nav a.current").get_attribute("title") == "Dashboard"
                    collapse.click()
                    page.keyboard.press("Control+k")
                    assert page.locator(".search input").evaluate(
                        "input=>input===document.activeElement"
                    )
                    for label, buckets in (
                        ("7D", 7),
                        ("30D", 30),
                        ("1Y", 12),
                        ("All", None),
                        ("6M", 6),
                    ):
                        page.get_by_role("link", name=label, exact=True).click()
                        active_period = page.locator(".trend-periods [aria-current]")
                        assert active_period.inner_text() == label
                        chart = page.locator("#trend")
                        chart.evaluate("canvas => Chart.getChart(canvas)")
                        if buckets:
                            assert (
                                chart.evaluate(
                                    "canvas => JSON.parse(canvas.dataset.series).labels.length"
                                )
                                == buckets
                            )
                    page.locator(".chart-data summary").click()
                    assert page.locator(".chart-data li").count() == 6
                    page.locator(".chart-data summary").click()
                    page.locator(".attention a").first.click()
                    assert page.url == base + "/overdue"
                    visit("")
                    for href in ("/fines?status=unpaid", "/loans?status=due-today"):
                        page.locator(f'.attention a[href="{href}"]').click()
                        assert page.url == base + href
                        assert (
                            page.locator('select[name="status"]').input_value()
                            == href.split("=")[1]
                        )
                        visit("")
                    assert page.locator(".activity-list li").count() == 8
                    page.get_by_role("link", name="View all recent activity").click()
                    assert page.locator(".activity-list li").count() == 25
                    page.get_by_role("link", name="Next").click()
                    assert "view=activity" in page.url
                    visit("")
                    assert page.locator(".category:visible").count() == 7
                    page.locator(".category-more summary").click()
                    assert page.locator(".category:visible").count() == 18
                if width < 991:
                    page.locator("#toggle").click()
                    assert page.locator("nav .current").is_visible()
                    duration = page.locator("#menu").evaluate(
                        "el => getComputedStyle(el).transitionDuration"
                    )
                    assert duration.startswith("0s" if width == 360 else "0.16s")
                    page.keyboard.press("Escape")
                    assert page.locator("#toggle").evaluate("b=>b===document.activeElement")
                    assert page.locator("#menu").evaluate("el=>el.inert")
                    page.locator("#toggle").click()
                    page.locator("#close-menu").click()
                    page.locator("#search-toggle").click()
                    search = page.locator(".search input")
                    search.fill("Grewal")
                    search.press("Enter")
                    page.get_by_text("Higher Engineering Mathematics", exact=False).first.wait_for()
                for path in (
                    "catalogue",
                    "catalogue?p=2",
                    "members",
                    "loans",
                    "fines",
                    "history",
                    "reports",
                    "reports?report=borrowing",
                    "edit-book",
                    "edit-member",
                    "issue",
                    "settings",
                ):
                    visit(
                        path,
                        {
                            (390, "loans"): "loans",
                            (1024, "edit-book"): "book",
                            (768, "reports"): "reports",
                            (390, "catalogue"): "catalogue",
                        }.get((width, path)),
                    )
                    if path in ("edit-book", "edit-member", "issue", "settings"):
                        assert page.locator("main form.grid button").is_visible()
                print("Layout passed:", width, flush=True)
            page.set_viewport_size({"width": 390, "height": 900})
            width = 390
            visit("book?id=46", "designed-cover")
            assert page.locator(".tile .edition").is_visible()
            if "--online-covers" in sys.argv:
                for bid, shot in [(1, "reading-cover"), (33, "engineering-cover")]:
                    visit(f"book?id={bid}", shot)
                    assert page.locator(".tile img.loaded").count() == 1
            visit("book?id=48", "cover")
            page.locator(".cover img").evaluate("img=>img.decode()")
            page.route("**/basicmotorcontrol.webp", lambda route: route.abort())
            visit("catalogue?q=Basic+Motor")
            page.locator(".tile img").wait_for(state="detached")
            assert page.locator(".tile").inner_text().strip() == "BMC"
            page.locator(".account summary").click()
            submit("Member")
            assert page.locator("a[href='/settings']").count() == 0
            visit("profile", "member")
            assert page.locator("main .panel h2").first.inner_text() == "Lavish"
            visit("loans")
            visit("fines")
        else:
            width = 1280
            page.set_viewport_size({"width": width, "height": 930})
            visit("environment")
            submit("Confirm switch")
            assert page.url == base + "/welcome"
            assert page.locator('a[href="/register"]').is_visible()
            if "--screenshots" in sys.argv:
                visit("welcome", "production-welcome")
                page.set_viewport_size({"width": 360, "height": 800})
                visit("welcome", "production-welcome-mobile")
                page.set_viewport_size({"width": width, "height": 930})
            page.get_by_role("link", name="Sign in").click()
            page.get_by_text("No library registered yet").wait_for()
            assert page.locator('a[href="/register"]').is_visible()
            page.go_back()
            page.get_by_role("link", name="Register your library").click()
            assert page.url == base + "/register"
            visit("register", "setup")
            assert page.locator("[name=library]").input_value() == ""
            assert page.locator("select[name=currency]").input_value() == "INR"
            password = secrets.token_urlsafe(18) + "!A1"
            submit(
                "Create library",
                library="Green Valley Library",
                name="Priya Singh",
                email="priya@college.example",
                password=password,
                confirm=password,
            )
            page.get_by_text("Library created.", exact=False).first.wait_for()
            visit("", "empty")
            assert page.locator(".institution strong").inner_text() == "Green Valley Library"
            page.set_viewport_size({"width": 360, "height": 800})
            width = 360
            visit("", "production-registered")
            assert page.locator(".compact-brand small").inner_text() == "Green Valley Library"
            visit("edit-member")
            submit("Save profile", name="Arjun Kumar", email="arjun@college.example")
            visit("edit-book")
            submit("Save book", title="The Art of Bridges", author="Mira Sen", category="Engineering")
            visit("members")
            page.locator("a.identity").filter(has_text="Arjun Kumar").click()
            page.locator('a[href^="/issue?member="]').click()
            assert page.locator("select[name=member]").input_value() == "2"
            page.locator("select[name=book]").select_option(index=1)
            if "--screenshots" in sys.argv:
                page.screenshot(path="docs/issue-selected.png")
            submit("Issue book")
            visit("member?id=2", "issue-profile")
            assert "The Art of Bridges" in page.locator("tbody").inner_text()
            visit("history", "issue-history")
            assert "Arjun Kumar" in page.locator("tbody").inner_text()
            visit("loans")
            accept_dialogs = False
            page.get_by_role("button", name="Return", exact=True).first.click()
            assert page.locator("form[aria-busy]").count() == 0
            assert "The Art of Bridges" in page.locator("tbody").inner_text()
            accept_dialogs = True
            submit("Return")
            page.get_by_text("Book returned.", exact=True).wait_for()
            visit("edit-member")
            submit("Save profile", name="Nisha Rao", email="nisha@college.example")
            visit("edit-member?id=3")
            page.get_by_text("Invite member", exact=True).click()
            submit("Create invitation", current=password)
            invitation = page.locator("input[readonly]").input_value()
            visit("")
            page.locator(".account summary").click()
            submit("Sign out")
            page.get_by_role("link", name="Switch back to Demo mode").click()
            submit("Confirm switch")
            visit("environment")
            submit("Confirm switch")
            assert page.url == base + "/welcome"
            page.get_by_role("link", name="Create member account").click()
            visit("register", "create-account-mobile")
            if "--screenshots" in sys.argv:
                page.set_viewport_size({"width": 1280, "height": 860})
                visit("register", "create-account")
                page.set_viewport_size({"width": width, "height": 800})
            reader_password = secrets.token_urlsafe(18) + "!A1"
            submit(
                "Create account",
                invitation=invitation,
                email="nisha@college.example",
                password=reader_password,
                confirm=reader_password,
            )
            page.get_by_text("Account created.", exact=False).first.wait_for()
            assert not page.locator("a[href='/settings']").count()
            page.locator(".account summary").click()
            submit("Sign out")
            visit("welcome")
            page.get_by_role("link", name="Sign in").click()
            visit("login", "returning-login")
            assert page.title() == "Sign in · Green Valley Library · LIBRA 2.0"
            submit("Sign in", email="priya@college.example", password="wrong")
            page.get_by_role("alert").filter(
                has_text="Email or password not recognized."
            ).wait_for()
            assert page.locator('a[href="/register"]').is_visible()
            assert page.locator('a[href="/environment"]').is_visible()
            submit("Sign in", email="priya@college.example", password=password)
            page.locator("canvas").wait_for()
            other = browser.browser_type.launch(channel="chrome", headless=True)
            try:
                second = other.new_page()
                second.set_default_timeout(15000)
                second.goto(base + "/environment")
                second.get_by_role("button", name="Confirm switch").click()
                second.get_by_role("link", name="Sign in").click()
                second.locator("[name=email]").fill("priya@college.example")
                second.locator("[name=password]").fill(password)
                second.get_by_role("button", name="Sign in").click()
                second.locator("canvas").wait_for()
                visit("profile")
                page.get_by_text("Active sessions (2)").click()
                submit("Sign out other sessions")
                second.goto(base + "/profile")
                second.get_by_role("link", name="Sign in").click()
                second.get_by_role("link", name="Forgot password?").click()
                visit("edit-member?id=2")
                page.get_by_text("Set up or recover sign-in").click()
                submit("Issue recovery code", current=password)
                code = page.locator("input[readonly]").input_value()
                new = secrets.token_urlsafe(18) + "!A1"
                for key, value in (("code", code), ("password", new), ("confirm", new)):
                    second.locator(f"[name={key}]").fill(value)
                second.get_by_role("button", name="Reset password").click()
                second.locator("[name=email]").fill("arjun@college.example")
                second.locator("[name=password]").fill(new)
                second.get_by_role("button", name="Sign in").click()
                second.locator(".account summary").wait_for()
                assert not second.locator("a[href='/settings']").count()
                print("Two Chrome processes, session revocation and assisted member access passed")
            finally:
                other.close()
            visit("register-library")
            assert page.locator("[name=library]").input_value() == ""
            submit(
                "Create library",
                library_id="north-campus",
                library="North Campus Library",
                name="North Librarian",
                email="priya@college.example",
                password=password,
                confirm=password,
            )
            page.get_by_text("Your library ID is north-campus", exact=False).wait_for()
            visit("catalogue")
            assert page.title() == "Catalogue · North Campus Library · LIBRA 2.0"
            assert "The Art of Bridges" not in page.locator("main").inner_text()
            visit("settings")
            long_name = "North Campus " + "A" * 137
            submit("Save settings", library=long_name)
            visit("")
            assert page.locator(".institution strong").text_content() == long_name
            assert page.locator(".compact-brand small").text_content() == long_name
            visit("libraries")
            submit("Continue to sign in", library_id="default")
            submit("Sign in", email="priya@college.example", password=password)
            visit("catalogue")
            assert page.title() == "Catalogue · Green Valley Library · LIBRA 2.0"
            assert "The Art of Bridges" in page.locator("main").inner_text()
            print("Multiple library registration and separate catalogues passed")
            print("Production onboarding and mobile circulation passed")
        assert not errors, errors
    finally:
        page.close()
        server.shutdown()
        server.server_close()
        if "workspaces" in app.extensions:
            app.extensions["workspaces"].close()
        for engine in app.extensions["engines"].values():
            engine.dispose()


if __name__ == "__main__":
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel="chrome", headless=True)
        for mode in ("hosted-demo", "local"):
            with TemporaryDirectory() as folder:
                check(browser, folder, mode)
        browser.close()
