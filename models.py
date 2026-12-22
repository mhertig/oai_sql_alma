from sqlalchemy import Column, Integer, String, Text, Date, DateTime, ForeignKey, ForeignKeyConstraint, BigInteger
from sqlalchemy.orm import declarative_base, relationship

Base = declarative_base()

# ---------------------------
# MARC RECORD STRUCTURE
# ---------------------------

class Record(Base):
    __tablename__ = "records"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    status = Column(String, default="active")
    nz_id = Column(Integer, nullable=True)
    ldr = Column(Text, nullable=True)
    creation_yymmdd = Column(String(6), nullable=True)
    creation_date = Column(Date, nullable=True)
    last_modified = Column(DateTime, nullable=True)

    fields = relationship("Field", back_populates="record", cascade="all, delete-orphan")


class Field(Base):
    __tablename__ = "fields"

    record_id = Column(BigInteger, ForeignKey("records.id", ondelete="CASCADE"), primary_key=True)
    num = Column(Integer, primary_key=True)  # sequential number inside record
    tag = Column(String(3), nullable=False)
    i1 = Column(String(1), nullable=True)
    i2 = Column(String(1), nullable=True)
    data = Column(Text, nullable=True)

    record = relationship("Record", back_populates="fields")
    subfields = relationship("Subfield", back_populates="field", cascade="all, delete-orphan")


class Subfield(Base):
    __tablename__ = "subfields"

    record_id = Column(BigInteger, primary_key=True)
    field_num = Column(Integer, primary_key=True)
    num = Column(Integer, primary_key=True)  # sequential inside field
    code = Column(String(1), nullable=False)
    data = Column(Text, nullable=True)

    __table_args__ = (
        ForeignKeyConstraint(
            ["record_id", "field_num"],
            ["fields.record_id", "fields.num"],
            ondelete="CASCADE",
        ),
    )

    field = relationship("Field", back_populates="subfields")

# ---------------------------
# HARVEST STATE TRACKING
# ---------------------------

class HarvestState(Base):
    __tablename__ = "harvest_state"

    id = Column(Integer, primary_key=True, autoincrement=True)
    start_time = Column(DateTime, nullable=False)     # when this harvest attempt started
    end_time = Column(DateTime, nullable=True)        # when finished (null if interrupted)
    status = Column(String, nullable=False, default="running")
    last_token = Column(Text, nullable=True)          # resumptionToken if interrupted

    def elapsed_time(self):
        """
        Compute elapsed time (so far, if still running or interrupted).
        """
        if self.end_time:
            return self.end_time - self.start_time
        from datetime import datetime
        return datetime.utcnow() - self.start_time
