# Dependency Security Risk Register

## CVE-2026-137940

- Package: Pillow
- Installed version: 13.0.0
- Dependency chain: TensorFlow / TensorBoard / Pillow
- Status: Open
- Fixed version: None reported by the recorded audit
- Audit date: 2027-01-02

### Remediation attempts

Removing Pillow caused TensorBoard dependency validation
to fail.

Downgrading to Pillow 12.3.0 produced 43 known
vulnerabilities and was rejected.

### Exposure and controls

The intelligence service performs numerical emissions
estimation and anomaly detection.

Image processing is not an intended application feature.

The service operates on an internal Docker network.
Model artifacts are mounted read-only.

These controls reduce exposure but do not establish
that the vulnerability is unexploitable.

### Required action

Monitor upstream security releases, install an audited
fixed version when available, and repeat model acceptance
tests.

This vulnerability must remain visible in security reports.
Production risk acceptance has not been granted.
