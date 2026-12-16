from sqlalchemy import Boolean, Date, ForeignKey, Integer, String
from sqlalchemy import Column as C
from sqlalchemy.orm import declarative_base, relationship

from .covers import JACKETS

Base = declarative_base()


class Policy(Base):
    __tablename__ = "policy"
    id = C(Integer, primary_key=True)
    name = C(String)
    contact = C(String)
    currency = C(String)
    days = C(Integer)
    ceiling = C(Integer)
    rate = C(Integer)


class Person(Base):
    __tablename__ = "person"
    id = C(Integer, primary_key=True)
    name = C(String)
    email = C(String)
    phone = C(String)
    role = C(String)
    manages_staff = C(Boolean, default=False)
    password = C(String)
    active = C(Boolean)
    joined = C(Date)
    revision = C(Integer, default=1)
    loans = relationship("Loan", back_populates="member")


class Book(Base):
    __tablename__ = "book"
    id = C(Integer, primary_key=True)
    title = C(String)
    author = C(String)
    category = C(String)
    isbn = C(String)
    publisher = C(String)
    year = C(Integer)
    description = C(String)
    cover = C(String)
    archived = C(Boolean, default=False)
    copies = relationship("Copy", back_populates="book")

    @property
    def jacket(self):
        match = JACKETS.get(self.isbn)
        if not self.cover and match and (self.title, self.author) == (match.title, match.author):
            return match

    @property
    def monogram(self):
        if self.title.isdigit() and len(self.title) <= 4:
            return self.title
        words = [
            w
            for w in self.title.split()
            if w.lower() not in {"a", "an", "the", "and", "of", "to", "in", "&"}
        ]
        return (
            "".join(w[0] for w in words[:3]) if len(words) > 1 else (words or [self.title])[0][:2]
        ).upper()

    @property
    def cover_tone(self):
        return (sum(map(ord, self.category)) + ord(self.title[0])) % 7

    @property
    def available(self):
        return [c for c in self.copies if all(l.returned for l in c.loans)]


class Copy(Base):
    __tablename__ = "copy"
    id = C(Integer, primary_key=True)
    book_id = C(ForeignKey("book.id"))
    book = relationship(Book, back_populates="copies")
    loans = relationship("Loan", back_populates="copy")


class Loan(Base):
    __tablename__ = "loan"
    id = C(Integer, primary_key=True)
    copy_id = C(ForeignKey("copy.id"))
    member_id = C(ForeignKey("person.id"))
    issued = C(Date)
    due = C(Date)
    returned = C(Date)
    renewed = C(Date)
    rate = C(Integer)
    copy = relationship(Copy, back_populates="loans")
    member = relationship(Person, back_populates="loans")
    payments = relationship("Payment", back_populates="loan")

    def late(self, today):
        return max(0, ((self.returned or today) - self.due).days)

    def balance(self, today):
        return self.late(today) * self.rate - sum(p.amount for p in self.payments)


class Payment(Base):
    __tablename__ = "payment"
    id = C(Integer, primary_key=True)
    loan_id = C(ForeignKey("loan.id"))
    amount = C(Integer)
    paid = C(Date)
    loan = relationship(Loan, back_populates="payments")
