# Repository instructions

- Explain significant choices and verify each incremental change. Stop and report missing prerequisites. Ask before system-wide installs or changes to Windows security settings.
- Use fictional data only, including fixtures, logs and screenshots. Never connect to official government systems. Keep credentials, personal data and local databases out of Git.
- Keep React and TypeScript in frontend and Django REST Framework in backend. Use relative /api/ URLs. Keep business rules and validation on the server.
- Keep any future Claude integration isolated behind a backend service. Core workflows must function without keys, network access to AI providers or AI responses.
- Keep CARE deterministic, staff-controlled and independent of AI services. Use an explicit evaluation time for calculations. Keep insight visibility separate from ranking. Prefer framework conventions and justify additional dependencies.
- Keep Evaluation Lab data synthetic and independent of office records. Preserve the initial baseline under docs/baseline when testing future policy versions.
- Use PowerShell commands from README.md. Keep Python packages in backend/.venv and npm packages in frontend. Update requirements.txt or package-lock.json with dependency changes.
- Include migrations for schema changes and tests for API behavior and failure cases. Run the relevant README checks before handoff. Verify direct and proxied requests after integration changes.
- Update setup instructions when commands or configuration change. Report checks performed, limitations and remaining work.
