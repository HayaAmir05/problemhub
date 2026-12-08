# Project Overview (original idea — source of truth)

Our project is a web-based platform that connects people facing real-world problems with Computer Science and IT students who want to develop practical solutions. The main idea is to allow people to share problems they face in their daily lives, businesses, education, or other areas, while giving students an opportunity to discover these problems and turn them into software projects, semester projects, or Final Year Projects (FYPs).

## 1. User Roles and Authentication
Two main types of users: **Problem Submitters** and **Students/Project Builders**. Both sign in through a simple authentication process, preferably Google Sign-In, so users can access the platform without a lengthy registration.

Students can create a basic profile containing name, username, short bio, university, degree, skills, and optional GitHub or portfolio links. The profile is kept simple so students can get started quickly.

## 2. Problem Submission (Wishlist)
Problem Submitters log in and submit problems through a simple form: problem title, detailed description, and a relevant category. Suggested categories: Education and Learning, Business and Small Businesses, Productivity and Daily Life, Healthcare and Wellbeing, Finance and Record Keeping, Environment and Community, Other.

The form may also ask whether the user would be interested in purchasing a solution if someone develops it, along with an optional estimated budget. This indicates potential demand. Submitted problems are stored in the database and linked to the submitter's account.

## 3. AI-Powered Problem Analysis
After a problem is submitted, an AI model analyzes it and generates additional information: a summarized explanation, possible solutions, suggested technologies and tools, implementation approaches, and an estimated level of complexity.

The platform may also use web-search capabilities to identify existing products, similar solutions, and useful online resources. The original problem submitted by the user remains separate from the AI-generated analysis.

## 4. Problem Discovery and Search
Students explore submitted problems through a search bar using keywords and categories. The platform displays matching problems with titles, descriptions, categories, and AI-generated analysis. Students open individual problem pages to understand requirements and decide what to work on.

Students independently choose problems according to their interests, skills, and project requirements. The platform will not automatically assign projects or require students to bid.

## 5. Project Showcase
Once students develop a solution, they use **Showcase Your Project** to submit completed work and link it to the original problem. A submission may include project title, description, technologies used, GitHub repository, live demo, and other links or media.

Multiple students may develop different solutions for the same problem. These projects are displayed on the corresponding problem page.

If the original problem submitter has an account, they may receive an email notification when a student submits a solution linked to their problem.

## 6. Public Visibility and Future Opportunities
Problem and project pages should be publicly discoverable through search engines such as Google, so people with similar problems can find existing wishes and showcased solutions, and students can reach potential users.

**FUTURE WORK — NOT IN THIS BUILD:** a system for purchasing completed solutions with the platform facilitating transactions and earning a commission. Payment processing, ownership transfer, licensing, and other monetization are for later phases.

## 7. Initial MVP Scope
The MVP focuses on: user authentication, basic student profiles, problem submission, categories, database storage, keyword-based problem search, AI-generated problem analysis, and project showcasing. Built with a modular architecture: Next.js + TypeScript frontend, FastAPI backend, PostgreSQL database, AI integration, and suitable cloud services.

Priority: a functional, user-friendly platform connecting real-world problems with student-developed solutions.
