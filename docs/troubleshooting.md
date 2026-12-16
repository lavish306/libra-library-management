# LIBRA 2.0 troubleshooting

| Symptom | Action |
| --- | --- |
| Python command missing | Install Python with PATH enabled. Check `python --version` on Windows or `python3 --version` on Unix. On Debian-based systems install `python3-venv` if needed. |
| Dependency installation failed | Check package-index access, available wheels for your Python version and disk space. For disconnected machines prepare wheels with `python -m pip download -r requirements.txt -d wheels` on a matching connected platform, then use `pip install --no-index --find-links wheels -r requirements.txt` in the target virtual environment. |
| Port already in use | Check for an existing LIBRA 2.0 window. Stop that process or set `LIBRA_PORT` to an unused local port before launching. |
| Browser did not open | Copy the printed loopback URL. Run the launcher from a terminal to see startup messages. |
| Switch or login seems lost | Use the same hostname, enable cookies and reopen the environment selector. Expired cookies start in demo. Login throttles after six failed attempts in five minutes. |
| Form expired | Reload after switching roles, signing in or changing environment in another tab. Repeat the action only after checking its current status. |
| Cannot issue or renew | Check for an available copy, an active member and room under the borrowing limit. Renewals are allowed once, on or before the due date. |
| Cannot save | Check for duplicate ISBN/email, invalid ISBN checksum, the password rules or an image larger than 500 KB. |
| Storage error | Stop extra instances and confirm the data directory is writable, private, local and has free space. Keep the original files. For database mismatch or migration failure, follow the backup procedure in `architecture.md`. |
| Lost credentials | Choose **Forgot password?** and request a private code from an authorized Librarian. [Recovery instructions and limitations](accounts.md). |
| Older demo content | An existing local demo keeps its records when you update LIBRA. To load the current samples, back up your edits first. Choose Librarian → Reset demo data. This discards demo edits only. |
| Public demo is slow to open | Render Free sleeps after 15 idle minutes. The first visit can take about a minute. |
| Migration fails on `DROP COLUMN` | Upgrade Python to a build with SQLite 3.35+ and restart with the existing data directory. |
