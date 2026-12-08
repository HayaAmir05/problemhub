"""Demo data for ProblemHub. Runs INSIDE the backend container (see scripts/seed.sh):

    docker compose exec -T backend python - [--no-wait] < scripts/seed.py

Idempotent: users, profiles, problems and projects are looked up first and only created when
missing, so running it twice creates no duplicates. It also (re)runs AI analyses that are still
pending or failed, using whatever AI_MODE the stack runs (mock / groq / anthropic).

Seed users get the same account id as mock login (AUTH_MODE=mock), so you can sign in as any of
them on the login page with their email (all @example.com, a reserved domain: no real people).
"""

import hashlib
import sys
import time
from decimal import Decimal

from sqlalchemy import select

from app.core.config import settings
from app.core.security import GoogleIdentity
from app.db.session import SessionLocal
from app.models.analysis import AnalysisStatus
from app.models.problem import Problem
from app.models.project import Project
from app.models.user import User, UserRole
from app.schemas.problem import ProblemIn
from app.schemas.profile import ProfileUpdate
from app.schemas.project import ProjectIn
from app.services.problems import create_problem, retry_analysis
from app.services.profiles import upsert_student_profile
from app.services.projects import create_project
from app.services.users import upsert_google_user
from app.tasks.analysis import AnalysisRunner

GROQ_WAIT_SECONDS = 70  # Groq free tier: 8K tokens/minute; one analysis uses most of that

SUBMITTERS = [
    ("ayesha.khan@example.com", "Ayesha Khan"),
    ("bilal.ahmed@example.com", "Bilal Ahmed"),
    ("maria.santos@example.com", "Maria Santos"),
    ("tom.becker@example.com", "Tom Becker"),
]

STUDENTS = [
    {
        "email": "hamza.raza@example.com",
        "name": "Hamza Raza",
        "username": "hamza_raza",
        "bio": "Final-year CS student who likes building tools for small shops. Into backend "
        "work and data.",
        "university": "FAST-NUCES Lahore",
        "degree": "BS Computer Science",
        "skills": ["Python", "FastAPI", "PostgreSQL", "React", "Docker"],
        "github_url": "https://github.com/hamza-raza-demo",
        "portfolio_url": "https://hamzaraza.example.com",
    },
    {
        "email": "fatima.noor@example.com",
        "name": "Fatima Noor",
        "username": "fatima_noor",
        "bio": "Software engineering student. Mobile apps, accessibility, and anything that "
        "helps patients and clinics.",
        "university": "NUST Islamabad",
        "degree": "BE Software Engineering",
        "skills": ["Flutter", "Dart", "Firebase", "UI/UX", "Node.js"],
        "github_url": "https://github.com/fatima-noor-demo",
        "portfolio_url": "https://fatimanoor.example.com",
    },
    {
        "email": "daniel.okafor@example.com",
        "name": "Daniel Okafor",
        "username": "daniel_okafor",
        "bio": "IT student working on web platforms for communities and NGOs. Next.js fan.",
        "university": "University of Lagos",
        "degree": "BSc Information Technology",
        "skills": ["TypeScript", "Next.js", "Tailwind CSS", "Supabase", "Maps APIs"],
        "github_url": "https://github.com/daniel-okafor-demo",
        "portfolio_url": None,
    },
]

# (key, submitter email, category slug, title, description, wants_to_buy, budget, currency)
PROBLEMS = [
    (
        "kiryana",
        "bilal.ahmed@example.com",
        "business-small-business",
        "Tracking udhaar (credit) for customers at my kiryana store",
        "I run a small kiryana store in Rawalpindi. Many regular customers buy on udhaar and pay "
        "at the end of the month. Right now I write everything in a register, pages get lost, and "
        "there are arguments about how much is owed. I want something simple on my phone that "
        "works in Urdu, records who took what, and can send a polite WhatsApp or SMS reminder. "
        "Internet at the shop is not always reliable.",
        True,
        Decimal("15000"),
        "PKR",
    ),
    (
        "loadshedding",
        "ayesha.khan@example.com",
        "productivity-daily-life",
        "Planning my day around load shedding schedules",
        "In our area of Karachi the electricity goes off two to four times a day and the schedule "
        "changes often. I work from home and also have to plan ironing, the water motor and "
        "charging the UPS. The official schedules are hard to find and are posted as images. "
        "I would love an app that shows the next outage for my area and reminds me 30 minutes "
        "before, so I can charge things and save my work.",
        False,
        None,
        "PKR",
    ),
    (
        "tuition",
        "ayesha.khan@example.com",
        "education-learning",
        "Keeping track of my home tuition students' progress",
        "I teach maths and physics to about 12 students at home (grades 8 to 10). I keep test "
        "marks on paper and parents keep asking how their child is doing. I want a simple way to "
        "record marks and attendance, see who is falling behind, and share a monthly progress "
        "report with parents without them needing to install anything.",
        True,
        Decimal("100"),
        "USD",
    ),
    (
        "clinic",
        "maria.santos@example.com",
        "healthcare-wellbeing",
        "Patients wait hours at our small clinic with no idea of their turn",
        "We are a two-doctor clinic. Patients arrive early and sit in a crowded waiting room for "
        "hours because they don't know when they will be seen. The receptionist calls names out "
        "loud. We would like patients to take a number, leave if they want, and get a message when "
        "they are about three patients away. Most patients have basic phones, not smartphones.",
        True,
        Decimal("800"),
        "USD",
    ),
    (
        "receipts",
        "tom.becker@example.com",
        "finance-record-keeping",
        "Freelancer receipts and expenses are a mess at tax time",
        "I'm a freelance designer. Every year I spend a full weekend going through photos of "
        "receipts, bank statements and emails to work out my deductible expenses. I'd like to "
        "snap a receipt, have the amount, date and vendor picked up automatically, tag it with a "
        "category and export a clean summary for my accountant at the end of the year.",
        False,
        None,
        "USD",
    ),
    (
        "cleanup",
        "maria.santos@example.com",
        "environment-community",
        "Organising neighbourhood clean-up drives without endless WhatsApp messages",
        "Our community group runs a clean-up every month. Coordination happens in a huge WhatsApp "
        "group: who brings gloves and bags, which street we cover, who actually showed up. "
        "Messages get lost and the same few people do everything. We need a way to post an event, "
        "let people sign up for tasks, and keep a simple record of what we collected over time.",
        False,
        None,
        "USD",
    ),
    (
        "library",
        "tom.becker@example.com",
        "education-learning",
        "Our school library still uses a paper register for book loans",
        "I volunteer at a small school library with about 3,000 books. Loans are written in a "
        "register, nobody knows which books are overdue, and finding out whether a book is on "
        "the shelf means walking over to check. We want a cheap system that teachers and students "
        "can search, with barcode scanning using a phone camera if possible.",
        True,
        Decimal("300"),
        "USD",
    ),
    (
        "medicines",
        "bilal.ahmed@example.com",
        "healthcare-wellbeing",
        "Helping my elderly parents take their medicines on time",
        "My parents are in their seventies and take six different medicines at different times. "
        "They often forget a dose or take one twice. I live in another city, so I can't check in "
        "person. I'd like reminders that are easy for them to understand, a simple way for them "
        "to confirm they took a dose, and an alert to me if a dose is missed.",
        False,
        None,
        "PKR",
    ),
]

# (problem key, student email, title, description, technologies, github, demo)
PROJECTS = [
    (
        "kiryana",
        "hamza.raza@example.com",
        "KhataBook Lite: offline-first credit ledger",
        "An offline-first PWA for shopkeepers to record udhaar per customer, with Urdu and English "
        "UI, sync when the internet is back, and a one-tap WhatsApp reminder with the balance due.",
        ["React", "PWA", "IndexedDB", "FastAPI", "PostgreSQL"],
        "https://github.com/hamza-raza-demo/khatabook-lite",
        "https://khatabook-lite.example.com",
    ),
    (
        "clinic",
        "fatima.noor@example.com",
        "QueueCare: SMS tokens for small clinics",
        "Reception issues a token from a tablet; patients get an SMS when they are three places "
        "away. Works with basic phones. Includes a waiting-room display and daily stats.",
        ["Flutter", "Firebase", "Twilio SMS", "Node.js"],
        "https://github.com/fatima-noor-demo/queuecare",
        None,
    ),
    (
        "cleanup",
        "daniel.okafor@example.com",
        "CleanStreet: community clean-up organiser",
        "Post a clean-up event on a map, split it into tasks (bags, gloves, streets), let "
        "volunteers sign up and check in, and track kilograms collected over time.",
        ["Next.js", "TypeScript", "Supabase", "Leaflet"],
        "https://github.com/daniel-okafor-demo/cleanstreet",
        "https://cleanstreet.example.com",
    ),
    (
        "tuition",
        "hamza.raza@example.com",
        "TutorTrack: marks and attendance for home tutors",
        "Tutors record marks and attendance in a few taps; parents get a monthly progress link "
        "(no app or login needed) with charts showing strengths and weak topics.",
        ["Next.js", "FastAPI", "PostgreSQL", "Chart.js"],
        "https://github.com/hamza-raza-demo/tutortrack",
        None,
    ),
]


def mock_sub(email: str) -> str:
    """Same id as frontend/lib/mock-google.ts mockSubject(): seed users can log in (mock mode)."""
    return "mock-" + hashlib.sha256(email.encode()).hexdigest()[:24]


def user_for(db, email: str, name: str, role: UserRole) -> User:
    identity = GoogleIdentity(sub=mock_sub(email), email=email, name=name, picture=None)
    user, _ = upsert_google_user(db, identity)
    if user.role is None:
        user.role = role
        db.commit()
    return user


def analyse(runner: AnalysisRunner, problem_id, title: str) -> str:
    started = time.monotonic()
    runner.run(problem_id)
    with SessionLocal() as db:
        analysis = db.get(Problem, problem_id).analysis
        status, error = analysis.status.value, analysis.error
    took = time.monotonic() - started
    suffix = f" ({error})" if error else ""
    print(f"    analysis {status} in {took:.0f}s{suffix}: {title}", flush=True)
    return status


def main() -> int:
    no_wait = "--no-wait" in sys.argv[1:]
    wait = 0 if (no_wait or settings.ai_mode != "groq") else GROQ_WAIT_SECONDS
    print(f"seed: AI_MODE={settings.ai_mode}, wait between analyses: {wait}s", flush=True)

    with SessionLocal() as db:
        print("seed: users", flush=True)
        submitters = {e: user_for(db, e, n, UserRole.submitter) for e, n in SUBMITTERS}
        students: dict[str, User] = {}
        for s in STUDENTS:
            user = user_for(db, s["email"], s["name"], UserRole.student)
            fields = {k: v for k, v in s.items() if k != "email"}
            students[s["email"]] = upsert_student_profile(db, user, ProfileUpdate(**fields))
            print(f"  student @{s['username']}", flush=True)

        print("seed: problems", flush=True)
        problems: dict[str, Problem] = {}
        to_analyse: list[tuple[object, str]] = []
        for key, email, category, title, desc, buy, budget, currency in PROBLEMS:
            owner = submitters[email]
            problem = db.scalar(
                select(Problem).where(Problem.submitter_id == owner.id, Problem.title == title)
            )
            if problem is None:
                data = ProblemIn(
                    title=title,
                    description=desc,
                    category=category,
                    wants_to_buy=buy,
                    estimated_budget=budget,
                    budget_currency=currency,
                )
                problem = create_problem(db, owner, data)
                print(f"  + {title}", flush=True)
            else:
                print(f"  = {title} (exists)", flush=True)
            problems[key] = problem
            analysis = problem.analysis
            if analysis.status == AnalysisStatus.failed and (
                analysis.attempts < settings.ai_max_attempts
            ):
                retry_analysis(db, problem, owner, settings.ai_max_attempts)
            if analysis.status == AnalysisStatus.pending:
                to_analyse.append((problem.id, title))

        print("seed: projects", flush=True)
        for key, email, title, desc, tech, github, demo in PROJECTS:
            problem, student = problems[key], students[email]
            exists = db.scalar(
                select(Project.id).where(
                    Project.problem_id == problem.id,
                    Project.student_id == student.id,
                    Project.title == title,
                )
            )
            if exists:
                print(f"  = {title} (exists)", flush=True)
                continue
            data = ProjectIn(
                title=title, description=desc, technologies=tech, github_url=github, demo_url=demo
            )
            create_project(db, problem, student, data)
            print(f"  + {title}", flush=True)

    print(f"seed: AI analyses to run: {len(to_analyse)}", flush=True)
    runner = AnalysisRunner()
    failed = 0
    for i, (problem_id, title) in enumerate(to_analyse):
        if i and wait:
            print(f"    waiting {wait}s (Groq free-tier limit)...", flush=True)
            time.sleep(wait)
        print(f"  [{i + 1}/{len(to_analyse)}]", flush=True)
        if analyse(runner, problem_id, title) != "completed":
            failed += 1

    print(
        f"seed: done. {len(PROBLEMS)} problems, {len(STUDENTS)} students, {len(PROJECTS)} "
        f"projects; {failed} analysis failure(s)."
        + (" Run the seed again to retry them." if failed else ""),
        flush=True,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
