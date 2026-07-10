# Platform Architecture

Status: Draft
Date: 2026-06-29
Owner: Maksym Riabov
Related document: [PRD](../../product/prd.md)
Robot runtime companion: [Robot Runtime Architecture](../robot-runtime/architecture.md)
AI/ML companion: [AI/ML Architecture](../ai-ml/architecture.md)

## 1. Scope

This document covers the existing platform requirements for remote supervision, job and fleet data, remote synchronization, access control, software updates, and subscription-backed operation.

## 2. Remote Supervisor Console

The remote supervisor console is part of the subscription-backed product value. It should allow a skilled supervisor to monitor and assist field technicians.

MVP remote console functions:

- Company login.
- Robot list.
- Active robot state.
- Active job state.
- Battery, water, tilt, stabilizer, actuator, and connectivity state.
- Current fault view.
- Selected camera stream where connectivity allows.
- Remote pause.
- Remote approval or rejection of proposed actions.
- Remote notes and intervention log.
- Job history.
- Fault history.

Remote control restrictions:

- Remote commands are disabled if the local operator locks out remote control.
- Remote commands cannot override physical emergency stop.
- Remote movement commands use stricter speed and range limits than local commands.
- Remote assisted actions require current telemetry and adequate visual context.
- All remote interventions are logged with user, timestamp, and action.

## 3. Job Data Model

The product needs job data for proof of work, route economics, support, and subscription value.

Core entities:

- Company.
- User.
- Robot.
- Site/customer reference.
- Job.
- Window.
- Cleaning pass.
- Fault event.
- Remote intervention.
- Maintenance event.

Minimum job fields:

- Job ID.
- Robot ID.
- Operator ID.
- Start/end timestamps.
- Site/customer reference.
- Completed windows.
- Skipped windows.
- Manual-cleaned windows.
- Second-pass windows.
- Runtime.
- Battery usage estimate.
- Water usage estimate.
- Faults.
- Remote interventions.
- Operator notes.
- Semantic site-map/boundary model version and any locally authorized manual-transit events.

Privacy note:

Image/video evidence should be opt-in or policy-controlled. The software should not assume it can permanently store all customer-site video.

## 4. Remote Sync

When connectivity allows, sync:

- Job summaries.
- Fault events.
- Robot utilization.
- Battery/water usage estimates.
- Maintenance counters.
- Selected diagnostics.
- Optional image evidence if policy allows.

Remote sync must tolerate intermittent cellular connectivity. Logs should be buffered locally and uploaded later.

## 5. Security And Access Control

Remote control affects physical hardware, so security is product-critical.

Requirements:

- Unique robot identity.
- Company ownership and enrollment.
- Role-based access: technician, supervisor, admin, support.
- Authenticated remote commands.
- Encrypted transport.
- Audit log for remote interventions.
- Local lockout of remote control.
- Support access only with company permission or explicit support mode.
- Secure update mechanism.
- Safe default behavior if auth or cloud services fail.

Support tooling should help diagnose robots without creating a hidden path to move hardware unexpectedly.

## 6. Software Updates

The subscription model implies continuing software improvement.

Update requirements:

- Update robot agent safely.
- Update local UI.
- Update fleet/cloud components continuously.
- Update firmware only through a controlled path with rollback or recovery plan.
- Avoid updates during active cleaning.
- Report update state to fleet dashboard.
- Preserve safety behavior if update fails.

Early prototypes can use manual updates. Commercial pilots should move toward managed updates.

## 7. Implementation Phases

### Phase S3: Remote Supervision

- Add robot-cloud connection.
- Add remote supervisor console.
- Stream selected camera remotely.
- Show robot/job/fault state remotely.
- Add remote pause.
- Add remote approval workflow.
- Log all remote interventions.

### Phase S6: Subscription And Fleet Hardening

- Add company accounts.
- Add role-based access.
- Add utilization and support telemetry.
- Add software update flow.
- Add maintenance counters.
- Add fleet-level reporting.

## 8. Acceptance Criteria

- Remote supervisor can view robot state when connectivity allows.
- Remote supervisor can pause or approve a bounded action without overriding local safety.

## 9. Open Questions

1. What latency is acceptable for remote supervision and approval?
2. What is the explicit remote-operation permission matrix for view-only, target approval, pause, low-speed drive, pole movement, stabilizer deployment, fault recovery, and manual-inspection requests?
3. Which actions require local approval, remote approval, both approvals, or are forbidden remotely?
4. What local lockout and physical-presence checks are required before remote movement or stabilizer commands are accepted?
5. What image/video evidence can be stored without creating customer privacy problems?
6. What telemetry should support see by default versus only after company approval?
7. What minimum remote/fleet features are needed to justify the first subscription pilot?
