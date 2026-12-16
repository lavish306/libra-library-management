# LIBRA 2.0 — CGC Library demo collection and artwork

## Sample records

`libra/seed.py` is the source for the reset command. The demo has two
librarians, 96 members, 50 titles and 271 individually tracked copies.
Names are synthetic combinations, email addresses use reserved `.example`
domains, and there are no sample phone numbers. On reset, a deterministic
sequence of 938 loans and 104 receipts is dated relative to the local day.
Overdues and amounts change as time passes. Demo policy: INR, 14 days,
five loans per member, ₹5.00 per day late.

The 32 earlier titles remain. Two old ISBNs pointed to different books;
the sample now uses [9780679775430](https://openlibrary.org/isbn/9780679775430)
for *The Wind-Up Bird Chronicle* and
[9780142424179](https://openlibrary.org/isbn/9780142424179) for
*The Fault in Our Stars*. These corrections affect seeds, not production.

## New shelf

ISBN links below are bibliographic references, not artwork licences.
Author lists, categories, years and publishers are stored with the seed.

| Textbook | Author(s), abbreviated here | ISBN-13 |
| --- | --- | --- |
| Introduction to Algorithms | Cormen, Leiserson, Rivest, Stein | [9780262046305](https://openlibrary.org/isbn/9780262046305) |
| Operating System Concepts | Silberschatz, Galvin, Gagne | [9781118063330](https://openlibrary.org/isbn/9781118063330) |
| Database System Concepts | Silberschatz, Korth, Sudarshan | [9780078022159](https://openlibrary.org/isbn/9780078022159) |
| Computer Networks | Tanenbaum, Wetherall | [9780132126953](https://openlibrary.org/isbn/9780132126953) |
| Software Engineering | Ian Sommerville | [9780133943030](https://openlibrary.org/isbn/9780133943030) |
| The C Programming Language | Kernighan, Ritchie | [9780131103627](https://openlibrary.org/isbn/9780131103627) |
| Artificial Intelligence: A Modern Approach | Russell, Norvig | [9780134610993](https://openlibrary.org/isbn/9780134610993) |
| Deep Learning | Goodfellow, Bengio, Courville | [9780262035613](https://openlibrary.org/isbn/9780262035613) |
| Pattern Recognition and Machine Learning | Christopher M. Bishop | [9780387310732](https://openlibrary.org/isbn/9780387310732) |
| Digital Design | Mano, Ciletti | [9780134549897](https://openlibrary.org/isbn/9780134549897) |
| Modern Control Engineering | Katsuhiko Ogata | [9780136156734](https://openlibrary.org/isbn/9780136156734) |
| Engineering Mechanics: Statics & Dynamics | R. C. Hibbeler | [9780133915426](https://openlibrary.org/isbn/9780133915426) |
| Higher Engineering Mathematics | B. S. Grewal | [9788193328491](https://openlibrary.org/isbn/9788193328491) |
| Fluid Mechanics | Frank M. White | [9780073398273](https://openlibrary.org/isbn/9780073398273) |
| Structural Analysis | R. C. Hibbeler | [9780133942842](https://openlibrary.org/isbn/9780133942842) |
| Basic Motor Control | Lee, Flinn | [9781774200742](https://opentextbc.ca/basicmotorcontrol/) |
| Project Management – 2nd Edition | Adrienne Watt | [9781774200124](https://opentextbc.ca/projectmanagement/) |
| Graphic Design and Print Production Fundamentals | Graphic Communications Open Textbook Collective | [9781989623664](https://opentextbc.ca/graphicdesign/) |

## Artwork notices

Reviewed 15 Dec 2026. For each included image, the BCcampus book page
identifies the **print** ISBN, author, edition, licence, image credits and
cover URL. The cover text was inspected against these records. The three
816 × 1056 JPEGs were resized without cropping and encoded as 224 × 290 WebP
thumbnails. Textbook material is used under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/);
separate photo terms are noted below. Artwork is outside the software MIT
licence. Download for free from the [B.C. Open Collection](https://collection.bccampus.ca/).

- `basicmotorcontrol.webp` — [Basic Motor Control](https://opentextbc.ca/basicmotorcontrol/),
  © 2020 Aaron Lee and Chad Flinn. “Voltmeter Troubleshoot” by the authors,
  CC BY 4.0. [Publisher image](https://opentextbc.ca/basicmotorcontrol/wp-content/uploads/sites/314/2022/12/OTB247-01-Basic-Motor-Control-COVER-STORE.jpg).
- `projectmanagement.webp` — [Project Management, 2nd ed.](https://opentextbc.ca/projectmanagement/),
  © 2014 Adrienne Watt. [Colors and lines…](https://www.flickr.com/photos/shashankgupta/4102692880/)
  by Shashank Gupta, CC BY 4.0 per publisher credit.
  [Publisher image](https://opentextbc.ca/projectmanagement/wp-content/uploads/sites/3/2022/12/OTB026-02-Project-Management-2nd-Edition-COVER-STORE.jpg).
- `graphicdesign.webp` — [Graphic Design and Print Production Fundamentals](https://opentextbc.ca/graphicdesign/)
  by Graphic Communications Open Textbook Collective, © 2015 Ken Jeffery.
  Cover montage: [Typing on a laptop](https://unsplash.com/photos/WNevBlZWCKA)
  by Simon Hattinga Verschure and [untitled](https://unsplash.com/photos/BVyNlchWqzs)
  by Amador Loureiro, [Unsplash licence](https://unsplash.com/license).
  [Publisher image](https://opentextbc.ca/graphicdesign/wp-content/uploads/sites/42/2022/12/OTB098-01-Graphic-Design-and-Print-Production-Fundamentals-COVER-STORE.jpg).

Keep credits with redistributed thumbnails. `libra/covers.py` restricts
publisher matches to the recorded ISBN, author and title. A librarian's
own uploaded cover takes priority.

## Demo-only Open Library images

The [Open Library Covers API](https://openlibrary.org/dev/docs/api/covers)
serves medium thumbnails by ISBN using
`https://covers.openlibrary.org/b/isbn/{ISBN}-M.jpg?default=false`.
The first 12 matches were compared with the earlier private thumbnails.
Of 47 candidate books, 43 had suitable images at review. The browser loads
these lazily only for matching demo ISBN, title, author, year and publisher.
See `libra/seed.py` for the edition records and cover URL matching.
Copyright stays with the respective rights holders; API availability is
not a redistribution licence. No commercial jacket files are bundled.
Review rights separately before publishing screenshots.

*Fluid Mechanics* and *The Little Book of Hygge* returned no usable image.
*Modern Control Engineering* showed a title page and *The Power of Habit*
an anniversary edition. These four have original typographic designs.
Other failed loads leave a local monogram. The service may change or throttle
images. Requests disclose the visitor's IP and sample ISBN to Open Library
and its Internet Archive delivery hosts, without a referring page.
Production does not make these requests.
