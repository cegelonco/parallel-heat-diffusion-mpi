# AGENTS.md — Required LLM interaction logging for the MPI heat-diffusion project

This repository is assessed under Section 12 (“Use of AI and LLMs”) of the project handout.

For **every** interaction with ChatGPT or any other LLM, including assistance that is rejected or fails:

1. **Append** a new entry to `llm_log/LOG.md` with the original date/time and timezone, the team member, exact tool and model, the user's **full verbatim prompt**, and the assistant's **full verbatim reply**. Do not substitute a summary.
2. Record every file created/modified and line ranges (from a patch or Git diff) when available, together with the relevant commit.
3. Preserve raw transcript exports and attachments under `llm_log/` with clear filenames. Never invent missing interactions, dates, people, or model identifiers.
4. Do **not** edit/delete earlier entries. If a correction is necessary, append a correction and cite the original entry.
5. Commit the log changes together with any code changes.
6. If the tool cannot automatically append to disk, explicitly provide a complete entry to the operator to paste in the log, and state that manual inclusion is needed.

**Audit note:** A retrospective *index* in `llm_log/LOG.md` is not a replacement for the complete original ChatGPT conversation. Attach the verbatim raw transcript before submission.
