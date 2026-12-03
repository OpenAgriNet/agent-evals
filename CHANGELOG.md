# Changelog

## [Unreleased]

### Added
- Mock data for every capability, with good, yellow and bad cases (#266)
- A first dataset: 51 sessions across the seven capabilities (#266)
- The DSS door, serving the mock data in the network's format (#266)
- The DSS adapter (#266)
- The `kind` and `not_contains` checks (#266)
- A command to run a dataset and mark it, with a report per record (#266)

### Changed
- `contains` ignores thousands separators, so "3,679" matches "3679" (#266)
