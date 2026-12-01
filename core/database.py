import hashlib
import os
from datetime import datetime,timezone
from typing import Optional,List
from sqlmodel import SQLModel,Field,Session,create_engine,select

# 1.DATABASE TABLE DEFINATION
class JobRecord(SQLModel, table=True):#table=keyword
    __tablename__="jobs"#keyword

    id: Optional[int] = Field(default=None, primary_key=True)#by default it is index because primary key=T
    job_hash: str = Field(unique=True,index=True)#normal column doesnt get indexed automatically,so index=T
    title: str
    company: str
    location: str
    job_url: str
    description: str

    # State machine: NEW --> SCORED --> TAILORED -->APPROVED/REJECTED status is updated in this order next in script
    status: str = Field(default='NEW', index=True)

    # AI Outputs stored as json strings
    match_score: Optional[int] = None# We have both match score and score json because it store only score
    score_json: Optional[str] = None# it store whole info along with score ,why we got that score,missing skill,etc
    tailored_json: Optional[str] = None
    pdf_path: Optional[str] = None

    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))#tells Python to run the clock function fresh every time a new job is created

    # 2.DATABASE ENGINE SETUP
    # Get the database URL from system settings(.env(<-u should use load_dotenv)), or use the local SQLite file as a backup
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///data/jobs.db")

# Allow multiple requests at the same time if using SQLite(if True 1 request at once), otherwise use empty rules
connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}

# Build the main database connection engine using the address and safety rules above
engine = create_engine(DATABASE_URL, connect_args=connect_args)

# Define a startup function that sets up the database and returns nothing
def init_db() -> None:
    # Check if we are using a local SQLite database file
    if DATABASE_URL.startswith("sqlite"):
        # Create the 'data' folder if it is missing,if not missing than it skips creaating because exist_ok=true
        os.makedirs("data",exist_ok=True)#used mkedirs instead mkdir becoz it supports exist_ok=True,so that
    SQLModel.metadata.create_all(engine)  #^if folder is already presnt than it won create duplicate or crash
    #metadata we have used beacuse it is a bluprint(table we defined above)which we give to engine

#3.HELPER FUNCTIONS (CRUD DUPLICATIONS)

def compute_job_hash(company: str,title: str,location: str) -> str:
    """creates a  unique digital fingerprint for a job post,using above parameters"""
    raw = f"{company.strip().lower()}|{title.strip().lower()}|{location.strip().lower()}"#strips removes whitespace,tab,extarline etc
    return hashlib.sha256(raw.encode('utf-8')).hexdigest()#.encode(utf-8) because haslib works with this only

def add_new_job(
        title: str, company: str, location: str, job_url: str, description: str
) -> Optional[JobRecord]:#optional becaue it will return either JobRecord or None
    """saves job only if we haven,t seen its fingerprint before"""
    job_hash = compute_job_hash(company,title,location)

    with Session(engine) as session:
        existing = session.exec(
            select(JobRecord).where(JobRecord.job_hash == job_hash)
        ).first()

        if existing:
            return None #Duplicate job skip it

        new_job = JobRecord(
            job_hash = job_hash,
            title = title,
            company = company,
            location= location,
            job_url= job_url,
            description= description,
            status= "NEW",#if u skip here its ok because above we have alrady set default as new
        )
        session.add(new_job)
        session.commit()
        session.refresh(new_job)
        return new_job

def get_job_by_status(status: str) -> List[JobRecord]:#note:this is just hint it has no impact on code or behaviour of code
    """Fetches all jobs currently sitting in a specific stage (e.g., 'NEW' or 'TAILORED')."""
    with Session(engine) as session:
        statement = select(JobRecord).where(JobRecord.status == status)
        return list(session.exec(statement).all())

def update_job_record(job_id: int, **updates)->Optional[JobRecord]:

    with Session(engine) as session:
        job = session.get(JobRecord, job_id)

        if not job:
            return None
        for key,value in updates.items():
            setattr(job,key,value)#setattr(object,name,value)
        session.add(job)
        session.commit()
        session.refresh(job)
        return job