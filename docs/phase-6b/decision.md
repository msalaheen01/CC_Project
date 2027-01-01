# Decision 6B · Cloud API first for fictional development

The owner approved prioritizing existing vision APIs for intake transcription. The experiment asks whether staff can spend less time transcribing and correcting forms. Hosting handwriting models, obtaining a GPU or training on volunteers' work would add cost without answering that question directly.

For this experiment only, the owner may separately approve a paid, full-page OpenAI test of a reviewed fictional development capture. This revises the local-only, crop-only research direction in [6A](../phase-6a/README.md). A full page preserves labels and neighboring context on photos. It also discloses more pixels, including handwriting that can identify volunteers. Obtain specific permission for that disclosure. Keep manual transcription as the baseline and optional registered Tesseract crops as a local comparison. If full-page results show systematic errors, separately version a crop experiment on development pages before freezing the protocol.

The command has no web route, database queries, tools, automatic write-back or model fallback. It uses the same approved fields and local review contract. Files are controlled by the local operator. The external service receives a cleaned image, static instructions and a transcription schema. This design does not implement the process isolation, document review, retention enforcement or access auditing needed for operational deployment.

Keep CARE 1.1 and all case, communication and follow-up workflows independent. No TKL work, held-out testing or approval for real records is included. Revisit model availability, costs, vendor terms, consent and privacy before advancing.
