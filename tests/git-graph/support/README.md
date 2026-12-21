# Synthetic fixtures

`unit/test_portable.py` owns the reusable temporary fixture. Integration and
security suites reuse its setup and Git helper through a module import. Fixture
configuration supplies an explicit fictional author/committer, disables global
and system Git configuration, disables templates/hooks and maintenance, and
imports synthetic commits using fast-import. Discovery and multilingual tests
create equivalent isolated temporary fixtures. Never point these helpers at a
real user repository or run an installed Codex CLI in them.
