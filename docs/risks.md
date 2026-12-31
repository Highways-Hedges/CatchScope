# Risk list

Kept in the style of ISO 14971: each way a patient or the hospital could be
harmed, how bad and how likely it is, and what the software does about it.
Update this file in the same change that adds, removes or alters a risk.

Severity: 1 minor, 2 moderate, 3 serious. Likelihood before controls: 1 rare,
2 occasional, 3 frequent.

| ID | What could go wrong | Harm | Sev | Lik | Controls | State |
| --- | --- | --- | --- | --- | --- | --- |
| R1 | Images or a report are filed under the wrong patient | Wrong treatment, privacy breach | 3 | 2 | Patient banner on the live screen; confirm step at case start; worklist instead of typing; no patient created in the hospital system silently | Planned (phase 1) |
| R2 | A recording is lost through a crash or power cut | Procedure may need repeating; legal record missing | 3 | 2 | Capture in its own process; video written in short flushed segments; power-cut test before each release | Planned (phase 1) |
| R3 | The disk fills during a case | Recording stops unnoticed | 3 | 2 | Free-space check before a case; warning while recording; archive rule | Planned (phase 1) |
| R4 | The video signal is lost and nobody notices | Stills and video missing | 2 | 2 | `signal_lost` on every capture source; picture cleared and reason shown | Started (phase 0: shown in status bar) |
| R5 | The doctor steers the scope from the CatchScope picture, which is delayed or frozen | Injury | 3 | 1 | Intended-use statement; manual; set-up guide requires a direct feed to the scope monitor | Started (phase 0: statement in README and About) |
| R6 | A signed report is changed without trace | Legal and clinical harm | 3 | 1 | Signing locks the report; amendments keep every signed version; audit trail | Planned (phase 2) |
| R7 | A report or images fail to reach the hospital system and nobody knows | Report missing from the patient's record | 2 | 2 | Upload queue with visible "waiting" list and retry | Planned (phase 4) |
| R8 | Patient data leaks from a disc, pen drive, backup or stolen computer | Privacy breach | 3 | 2 | Encrypted database and backups; optional password on exports; anonymised export; export audit trail | Planned (phase 3) |
| R9 | Colours or picture shape are wrong after capture | Misleading record | 2 | 2 | Stills saved from the full-resolution frame; colour range and aspect settings per device; set-up wizard test picture | Planned (phase 1) |
| R10 | A capture card works on one operating system and not another | No capture on the day | 2 | 3 | Three capture backends; device profiles; published compatibility table | Planned (phase 1) |
| R11 | The operator guides a catheter, wire or implant from the CatchScope picture, which is delayed or frozen | Injury | 3 | 1 | Intended-use statement names the X-ray rooms; the machine's own monitor stays in use | Started (statement in README and About) |
| R12 | An X-ray picture is cropped or reshaped, so an edge with a finding or an implant end is lost | Misleading record | 2 | 2 | In the X-ray rooms pictures are shown, marked and printed whole on black; the saved file is always the full frame | Done for the report, the Pick step and hand-over; small thumbnails are still cut |
| R13 | The radiation dose or screening time is mistyped on the report | Wrong dose record | 2 | 2 | Fields are free text copied from the machine, with its unit; the machine's own dose record stays the official one; a DICOM dose report fills empty lines with the machine's numbers and units, never converted | Started |
| R14 | The wrong side or body part is recorded for a C-arm case | Misleading record | 3 | 1 | "Body part and side" line on the report; doctor signs the report | Started |
| R15 | X-ray pictures sent over the network are filed under the wrong patient | Wrong treatment, privacy breach | 3 | 2 | Pictures enter the open case only when the DICOM patient ID matches the hospital number; all others wait and need a named confirmation that shows both patients; nothing is added unasked | Done; untested on a real machine |
| R16 | Another device on the network sends false or unwanted pictures, or fills the disk | Misleading record, capture stops | 2 | 1 | Receiving is off by default; optional "only accept from this machine"; arrivals wait unless the patient number matches; receiving stops when less than 500 MB is free; hospital network only, stated in Settings and README | Started (no encryption or password: DICOM TLS not built) |
| R17 | A DICOM picture is shown too dark, too bright or inverted after conversion | Misleading record | 2 | 2 | The machine's stored window and inversion flags are used; the untouched DICOM file is kept with the case and handed over | Started |
