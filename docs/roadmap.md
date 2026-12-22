# Roadmap

| Phase | What is built | Done when |
| --- | --- | --- |
| 0. Foundations | Repository, licence, contribution guide, automated builds for three systems, virtual camera for tests, intended-use statement, risk list | An empty app installs on Linux, Windows and macOS from the build pipeline |
| 1. Capture core | Device set-up wizard with three capture backends and device profiles, live preview, stills, crash-safe recording, pedal and keys, patient and consultant entry, case list | A full procedure is recorded with stills against a hand-entered patient; the power-cut test passes |
| 2. Reporting | Templates for the four procedure families, pick-list scales, image layout, mark-up, PDF, sign and amend, hospital header | A doctor produces a signed, printed report in under 3 minutes after a routine case |
| 3. Export and safety | Patient copy folder and viewer, pen drive copy, disc burning, logins and roles, encryption, audit trail, backup | Release 0.5: usable by a standalone clinic |
| 4. Hospital system link | Connector interface, first connector, offline queue, CSV and folder connector | An ordered case appears on the worklist and its signed report and images reach the hospital system |
| 5. Trial and 1.0 | Two-week trial in one room, fixes, user manual, translations frame, signed installers, hardware table | Release 1.0 |
| Later | FHIR and DICOM connectors, several rooms sharing one server, registers and quality dashboards, more specialities | Chosen by users' requests |

## Capture backends (phase 1)

1. System camera interface through Qt Multimedia (Video4Linux, Media
   Foundation and DirectShow, AVFoundation). Default.
2. FFmpeg device input, including Blackmagic cards and network streams.
3. A GStreamer pipeline typed in by an administrator, for rare hardware.

All three implement `catchscope.capture.FrameSource`.
