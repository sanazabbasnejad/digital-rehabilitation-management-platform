# Digital Rehabilitation Management Platform

A Django-based rehabilitation management platform for coordinating patient care, appointments, exercise prescriptions, progress tracking, and role-based clinical workflows.

> **Portfolio-safe public version:** organization-specific branding, production/local databases, uploaded patient files, virtual environments, and secrets have been removed.

## Overview

The project demonstrates the design of a rehabilitation-centered clinical workflow system with separate experiences for patients/caregivers, practitioners, reception staff, and administrators.

The interface is primarily Persian/RTL and includes Jalali-date support and Tehran-localized display logic.

## Key Features

- Role-based authentication and dashboards
- Patient and caregiver record management
- Appointment scheduling and appointment-request workflows
- Department/service capacity and working-hour configuration
- Exercise library management
- Digital exercise prescriptions and exercise-day planning
- Patient-reported exercise feedback, including pain/fatigue tracking
- Practitioner-facing patient and feedback views
- SMS queueing, templates, reminders, and delivery status tracking
- Audit logs for important user/system actions
- Iranian mobile-number and national-ID normalization/validation
- Jalali date utilities for Persian-language workflows

## User Roles

The current implementation defines:

- Administrator
- Receptionist
- Doctor
- Occupational Therapist
- Physiotherapist
- Speech Therapist
- Patient / Caregiver

## Main Django Apps

```text
apps/
├── accounts/        # users, roles, authentication, dashboards
├── patients/        # patient/caregiver records
├── departments/     # services, capacity, working hours
├── appointments/    # scheduling and appointment requests
├── exercises/       # exercise library
├── prescriptions/   # digital exercise prescriptions
├── tracking/        # exercise feedback and progress-related records
├── notifications/   # SMS templates, queue, sending state
├── audit/           # activity/audit logging
└── core/            # common utilities, dates, validation, reports
```

## Technology Stack

- Python
- Django 5.2
- Django Templates
- SQLite for local development
- jdatetime
- HTML / CSS / JavaScript
- RTL Persian interface

## Privacy and Repository Sanitization

This public repository intentionally excludes:

- patient or caregiver database records
- `db.sqlite3`
- uploaded media
- virtual-environment files
- real credentials and secret keys
- organization-specific logo assets

No real patient database is included in this public portfolio version.

## Local Setup

Create and activate a virtual environment.

### Windows PowerShell

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

### macOS / Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
```

Install dependencies:

```bash
pip install -r requirements/base.txt
```

Optionally set a development secret in your environment.

### Windows PowerShell

```powershell
$env:DJANGO_SECRET_KEY="replace-with-a-local-development-secret"
```

### macOS / Linux

```bash
export DJANGO_SECRET_KEY="replace-with-a-local-development-secret"
```

Initialize the empty local database:

```bash
python manage.py migrate
python manage.py createsuperuser
```

Start the development server:

```bash
python manage.py runserver
```

Then open:

```text
http://127.0.0.1:8000/
```

## Notes

The notification module currently supports a development/console SMS backend architecture. A production SMS provider can be integrated through the backend abstraction without committing provider credentials.

This repository is presented as a software-engineering and digital-health portfolio project. It is not a deployed clinical system and does not include production patient data.

## Author

**Sanaz Abbasnejad**  
B.Sc. Candidate in Biomedical Engineering — Bioelectric Engineering  
Amirkabir University of Technology (Tehran Polytechnic)

Research interests: rehabilitation engineering, computer vision, biomedical signal processing, machine learning in healthcare, and technology-assisted rehabilitation.
