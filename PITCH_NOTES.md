# Pitch Notes

## 30-second opening

Classroom Guardian helps a teacher answer two questions during every lesson: who is actually here, and is the room still good for learning?

Our MVP is a local-first dashboard that uses a rotating QR for automatic attendance, a teacher override path for real-world corrections, and a shared environment panel that works in both replay mode and live sensor mode. At the end of class, the teacher gets one simple report with attendance rate, absences, late arrivals, the worst comfort period, and one practical recommendation.

## Why judges should care

- It solves a real classroom problem, not a fake AI one.
- It is feasible under school constraints: local, offline-friendly, single-dashboard, teacher-first.
- It is demo-safe because simulation and live mode use the same report pipeline.
- It is honest about sensor limitations and avoids fake CO2 claims.

## Likely judge questions

### Why QR instead of face recognition?
Because it is cheaper, safer, more realistic for schools, and much easier to deploy under the competition budget.

### What happens if the sensor fails?
Attendance still works. The dashboard stays usable and the report explicitly says environment data was limited.

### What makes this feasible after the competition?
The replay and live modes already share the same dashboard and reporting logic. The only next step is a simple local sensor bridge posting readings into the existing endpoint.

### What is innovative here?
The innovation is not pretending to use magic AI. It is the combination of automatic attendance, comfort monitoring, graceful fallback, and a teacher-ready final report in one local app that can actually survive demo day.
