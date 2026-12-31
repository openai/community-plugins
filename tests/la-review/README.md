# Loupe tests

The Loupe suite is offline and never launches external reviewers. The tests validate the catalog and explicit skill metadata, inspect the package boundary, exercise deterministic Git diff capture, and test the cold copied runner with local simulated reviewer commands. Runner checks cover a missing provider, a failed shell launch, exact scope forwarding, mixed outcomes, timeout cleanup, and reading the retained results with the packaged helper.

Run from the repository root:

```sh
npm run test:la-review
```

The test uses a disposable local Git repository and the host Python interpreter. It requires Python 3.6 or newer and Git, does not require provider credentials, and deletes its temporary fixture after a successful or failed assertion.
