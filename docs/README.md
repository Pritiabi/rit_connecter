# RIT Engage — Planning Documentation

This folder contains the complete pre-development planning package for **RIT Engage**. No implementation code exists yet — this package is meant for review and approval before development begins.

> **v2 note:** this package supersedes an earlier, broader 12-document draft. The tech stack is now a strict "use only" list (React/TypeScript/Vite/Tailwind/React Router; FastAPI/SQLAlchemy/Pydantic/JWT; PostgreSQL; Gemini) with no animation library, data-fetching library, or global state library — see [Architecture §4](02-architecture.md#4-frontend--feature-based-architecture-no-external-stateanimation-libraries) for how those concerns are handled instead. Functional requirements, non-functional requirements, and use cases are now folded into the SRS as sections rather than standalone files, and the sprint plan is folded into the Roadmap.

| # | Document | Contents |
|---|---|---|
| 1 | [Software Requirements Specification](01-SRS.md) | Purpose, scope, constraints, functional requirements, non-functional requirements, key use cases |
| 2 | [Software Architecture](02-architecture.md) | Layered/Clean Architecture, feature-based frontend, real-time design, AI integration, deployment |
| 3 | [Folder Structure](03-folder-structure.md) | Full frontend + backend directory trees |
| 4 | [Database Design](04-database-design.md) | ER diagram, table definitions, indexing strategy |
| 5 | [API Design](05-api-design.md) | REST endpoints + WebSocket event contract |
| 6 | [Frontend Page Structure](06-frontend-pages.md) | All screens by role, routes, key components, nav map |
| 7 | [Development Roadmap](07-roadmap.md) | 14-week phased plan with an embedded sprint breakdown and gates |

## Reading Order
**1** (what to build) → **2 → 3 → 4 → 5 → 6** (how it's built) → **7** (when it's built).

## Status
**Awaiting approval.** Per the project brief, no code will be generated until this documentation package is explicitly approved.
