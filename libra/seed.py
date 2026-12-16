from datetime import date, timedelta
from random import Random

from sqlalchemy import delete

from .db import transaction
from .models import Book, Copy, Loan, Payment, Person, Policy

TITLES = """9780735211292|Atomic Habits|James Clear|Self-development|2018|Avery
9780593135204|Project Hail Mary|Andy Weir|Science fiction|2021|Ballantine
9780062316097|Sapiens|Yuval Noah Harari|History|2015|Harper
9780143127550|Everything I Never Told You|Celeste Ng|Fiction|2015|Penguin
9780593652886|The Creative Act|Rick Rubin|Lifestyle|2023|Penguin
9780525559474|The Midnight Library|Matt Haig|Fiction|2020|Viking
9780441172719|Dune|Frank Herbert|Science fiction|1990|Ace
9780143127741|The Body Keeps the Score|Bessel van der Kolk|Psychology|2015|Penguin
9781455586691|Deep Work|Cal Newport|Self-development|2016|Grand Central
9780307887443|Ready Player One|Ernest Cline|Science fiction|2012|Broadway
9780374533557|Thinking, Fast and Slow|Daniel Kahneman|Psychology|2013|Farrar, Straus and Giroux
9780060850524|Brave New World|Aldous Huxley|Fiction|2006|Harper
9780062658807|The Little Book of Hygge|Meik Wiking|Lifestyle|2017|William Morrow
9780316769488|The Catcher in the Rye|J. D. Salinger|Fiction|1991|Little, Brown
9780679775430|The Wind-Up Bird Chronicle|Haruki Murakami|Fiction|1998|Vintage International
9780061120084|To Kill a Mockingbird|Harper Lee|Fiction|2006|Harper
9780141439518|Pride and Prejudice|Jane Austen|Fiction|2002|Penguin
9780399590504|Educated|Tara Westover|Biography|2018|Random House
9780812981605|The Power of Habit|Charles Duhigg|Psychology|2014|Random House
9781524763138|Becoming|Michelle Obama|Biography|2018|Crown
9780593422946|The Heaven & Earth Grocery Store|James McBride|Fiction|2023|Riverhead
9780307474278|The Da Vinci Code|Dan Brown|Fiction|2009|Anchor
9780553380163|A Brief History of Time|Stephen Hawking|Science|1998|Bantam
9780062315007|The Alchemist|Paulo Coelho|Fiction|2014|Harper
9780451524935|1984|George Orwell|Fiction|1950|Signet
9780804139298|Zero to One|Peter Thiel|Business|2014|Crown
9781878424310|The Four Agreements|Don Miguel Ruiz|Self-development|1997|Amber-Allen
9780307352156|Quiet|Susan Cain|Psychology|2013|Crown
9780385534635|The Night Circus|Erin Morgenstern|Fiction|2011|Doubleday
9780062457714|The Subtle Art of Not Giving a F*ck|Mark Manson|Self-development|2016|Harper
9780385490818|The Handmaid’s Tale|Margaret Atwood|Fiction|1998|Anchor
9780142424179|The Fault in Our Stars|John Green|Fiction|2014|Speak
9780262046305|Introduction to Algorithms|Thomas H. Cormen, Charles E. Leiserson, Ronald L. Rivest and Clifford Stein|Computer Science|2022|MIT Press
9781118063330|Operating System Concepts|Abraham Silberschatz, Peter B. Galvin and Greg Gagne|Computer Science|2013|Wiley
9780078022159|Database System Concepts|Abraham Silberschatz, Henry F. Korth and S. Sudarshan|Computer Science|2019|McGraw-Hill Education
9780132126953|Computer Networks|Andrew S. Tanenbaum and David J. Wetherall|Computer Science|2011|Pearson
9780133943030|Software Engineering|Ian Sommerville|Computer Science|2015|Pearson
9780131103627|The C Programming Language|Brian W. Kernighan and Dennis M. Ritchie|Computer Science|1988|Prentice Hall
9780134610993|Artificial Intelligence: A Modern Approach|Stuart Russell and Peter Norvig|AI and Data Science|2020|Pearson
9780262035613|Deep Learning|Ian Goodfellow, Yoshua Bengio and Aaron Courville|AI and Data Science|2016|MIT Press
9780387310732|Pattern Recognition and Machine Learning|Christopher M. Bishop|AI and Data Science|2006|Springer
9780134549897|Digital Design: With an Introduction to the Verilog HDL, VHDL, and SystemVerilog|M. Morris Mano and Michael D. Ciletti|Electronics|2017|Pearson
9780136156734|Modern Control Engineering|Katsuhiko Ogata|Electrical Engineering|2010|Prentice Hall
9780133915426|Engineering Mechanics: Statics & Dynamics|R. C. Hibbeler|Mechanical Engineering|2015|Pearson
9788193328491|Higher Engineering Mathematics|B. S. Grewal|Mathematics|2017|Khanna Publishers
9780073398273|Fluid Mechanics|Frank M. White|Mechanical Engineering|2015|McGraw-Hill Education
9780133942842|Structural Analysis|R. C. Hibbeler|Civil Engineering|2014|Pearson
9781774200742|Basic Motor Control|Aaron Lee and Chad Flinn|Electrical Engineering|2020|BCcampus
9781774200124|Project Management – 2nd Edition|Adrienne Watt|Engineering Management|2014|BCcampus
9781989623664|Graphic Design and Print Production Fundamentals|Graphic Communications Open Textbook Collective|Print Technology|2015|BCcampus"""

RATE = 500
GIVEN = [
    "Ananya",
    "Rohan",
    "Priya",
    "Arjun",
    "Kavya",
    "Aditya",
    "Sneha",
    "Ishaan",
    "Harpreet",
    "Tanvi",
    "Nikhil",
    "Meera",
    "Aditi",
    "Pranav",
    "Zoya",
    "Dev",
    "Nandini",
    "Rohit",
    "Simran",
    "Dhruv",
    "Isha",
    "Kabir",
    "Neha",
    "Akash",
    "Manpreet",
    "Tanishq",
    "Riya",
    "Aniket",
    "Avni",
    "Kartik",
    "Jasleen",
    "Naman",
    "Asha",
    "Vihaan",
    "Diya",
    "Vikram",
    "Siya",
    "Aarohi",
    "Varun",
    "Sahil",
    "Nisha",
    "Krish",
    "Mahima",
    "Anirudh",
    "Ishita",
    "Kunal",
    "Pooja",
    "Uday",
    "Sakshi",
    "Yash",
    "Anushka",
    "Siddharth",
    "Bhavna",
    "Samar",
    "Anjali",
    "Tejas",
    "Charu",
    "Rahul",
    "Navya",
    "Farhan",
    "Aparna",
    "Sarthak",
    "Jiya",
    "Prateek",
    "Radhika",
    "Abhinav",
    "Mansi",
    "Karan",
    "Ayesha",
    "Chirag",
    "Ritu",
    "Parth",
    "Alisha",
    "Vaibhav",
    "Pallavi",
    "Abhay",
    "Trisha",
    "Gaurav",
    "Preeti",
    "Suraj",
    "Sanya",
    "Aman",
    "Komal",
    "Ashwin",
    "Geeta",
    "Tarun",
    "Divya",
    "Kartika",
    "Raj",
    "Nitin",
    "Shreya",
    "Armaan",
    "Gurleen",
    "Ankit",
    "Vedika",
]
FAMILY = [
    "Sharma",
    "Verma",
    "Mehta",
    "Singh",
    "Kumar",
    "Patel",
    "Gupta",
    "Reddy",
    "Iyer",
    "Kaur",
    "Das",
    "Joshi",
    "Menon",
    "Bansal",
    "Rao",
    "Khan",
    "Chawla",
    "Nair",
    "Mishra",
    "Gill",
    "Kapoor",
    "Jain",
    "Ali",
    "Malhotra",
    "Bose",
    "Saini",
    "Yadav",
    "Desai",
    "Sen",
    "Choudhary",
    "Kulkarni",
    "Sandhu",
    "Shah",
    "Dutta",
    "Pandey",
    "Thomas",
]


# Only reviewed sample editions may cause a browser request. Never construct
# a remote URL from arbitrary librarian input.
DESIGNED_COVERS = {
    "9780062658807",
    "9780073398273",  # no image
    "9780812981605",  # anniversary jacket
    "9780136156734",  # interior title page
}
REVIEWED = {
    isbn: (title, author, int(year), publisher)
    for isbn, title, author, _, year, publisher in (
        line.split("|") for line in TITLES.splitlines()[:47]
    )
    if isbn not in DESIGNED_COVERS
}


def sample_cover(book):
    if not book.cover and REVIEWED.get(book.isbn) == (
        book.title,
        book.author,
        book.year,
        book.publisher,
    ):
        return f"https://covers.openlibrary.org/b/isbn/{book.isbn}-M.jpg?default=false"


def initialize(engine, reset=False):
    if not engine.url.database.endswith("demo.sqlite"):
        raise ValueError("Demo only")
    with transaction(engine) as db:
        if db.get(Policy, 1) and not reset:
            return
        for table in (Payment, Loan, Copy, Book, Person, Policy):
            db.execute(delete(table))
        rng = Random(240)
        now = date.today()
        db.add(Policy(id=1, name="CGC Library", currency="INR", days=14, rate=RATE, ceiling=5))
        # The role switcher uses the first active person in each role.
        names = ["Prachi", "Vivek Khanna", "Lavish"] + [
            f"{name} {FAMILY[i % len(FAMILY)]}" for i, name in enumerate(GIVEN, start=1)
        ]
        users = []
        for i, name in enumerate(names):
            u = Person(
                name=name,
                email=name.lower().replace(" ", ".") + "@college.example",
                active=True,
                role="Librarian" if i < 2 else "Member",
                manages_staff=i == 0,
                joined=now - timedelta(days=420 + rng.randrange(300)),
            )
            db.add(u)
            if i >= 2:
                users.append(u)
        copies = []
        for i, line in enumerate(TITLES.splitlines()):
            isbn, title, author, category, year, publisher = line.split("|")
            b = Book(
                title=title,
                author=author,
                category=category,
                isbn=isbn,
                year=int(year),
                publisher=publisher,
            )
            db.add(b)
            stock = rng.randint(2, 5) if i < 32 else rng.randint(6, 12)
            b.copies = [Copy() for _ in range(stock)]
            copies.extend(b.copies)
        db.flush()
        for period in range(14, 0, -1):
            rng.shuffle(copies)
            rng.shuffle(users)
            for i, c in enumerate(copies[: rng.randrange(34, 76)]):
                # Even the latest 16-day loan ends before the oldest current checkout.
                start = now - timedelta(days=period * 26 + 12 + rng.randrange(7))
                length = rng.randint(5, 16)
                loan = Loan(
                    member=users[i],
                    copy=c,
                    issued=start,
                    due=start + timedelta(days=14),
                    returned=start + timedelta(days=length),
                    rate=RATE,
                )
                db.add(loan)
                if length > 14 and rng.random() < 0.86:
                    db.add(Payment(loan=loan, amount=(length - 14) * RATE, paid=loan.returned))
        for i, c in enumerate(copies[:64]):
            age = rng.randint(15, 21) if i < 9 else rng.randrange(15)
            start = now - timedelta(days=age)
            loan = Loan(
                member=users[i], copy=c, issued=start, due=start + timedelta(days=14), rate=RATE
            )
            if 9 <= i < 21:
                loan.returned = now - timedelta(days=min(age, rng.randrange(4)))
            db.add(loan)
