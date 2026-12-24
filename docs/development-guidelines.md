# Development guidelines

## Git branching and pull requests

- `main` is the stable branch; `dev` is the shared integration branch.
- Create short-lived branches from the latest `dev`, such as `feature/job-search` or `fix/resume-validation`.
- Open pull requests into `dev`; use a separate release pull request to promote reviewed work from `dev` to `main`.
- Keep pull requests focused. Describe behavior, configuration changes, and how the change was checked.
- At least one teammate should review a pull request. Resolve comments and keep CI green before merging.
- Do not commit secrets, local `.env` files, database dumps, uploaded resumes, or generated build output.

## Coding standards

- Use Python type hints and clear, small functions. Keep FastAPI routers thin and put application behavior in services.
- Use consistent formatting and meaningful names. Add tests with feature work for behavior and edge cases.
- Keep frontend components focused; put HTTP calls behind the shared API client and service modules.
- Return stable, documented API shapes and use appropriate HTTP status codes.

## API naming

- Use plural resource nouns, lowercase paths, and path parameters for resource identifiers.
- Use HTTP methods for standard actions. Name explicit workflow actions clearly, such as `/applications/{id}/status`.
- Keep all application routes under `/api/v1`; update the API contract document when agreeing on new routes.

## Shared database rules

- Coordinate model and migration changes with the team before merging.
- Never edit an already applied migration; create a new migration for follow-up changes.
- Use SQLAlchemy sessions through the shared dependency, and keep database access out of route modules.
- Avoid destructive schema changes without a reviewed migration and a data migration/rollback plan.

## Team integration

- Pull the latest `dev` before starting work and before opening a pull request.
- Keep ownership within the shared modules and project structure; do not create separate developer projects.
- Coordinate edits to shared schemas, core configuration, and migrations to reduce conflicts.
- Add new environment variables to `.env.example` and documentation, using placeholders only.
- Raise cross-module contract changes early and agree on request/response shapes before parallel implementation.
