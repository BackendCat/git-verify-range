# Security

A report is wanted for:

- status 0 for a range in which a commit has no signature that counts, or that doesn't come after BASE, or that isn't the whole and true history;
- a merge that `--allow-clean-merges` takes though Git makes other files, or though a setting or a file in the repository steered it;
- a repository that makes the script or Git run something, or write outside its temporary folder;
- a text from a commit that changes what a terminal shows;
- a definition in a `specs/` folder that isn't what Git, OpenSSH or the standard says, or a theorem that is empty.

Not a vulnerability, since [the list of promises](docs/guarantees.md#what-we-do-not-promise) says it: a signed commit on a branch that it wasn't meant
for, a stolen key, and a history that takes long. Tell us all the same if you see a way to do better.

Please use "Report a vulnerability" on the Security tab of the repository, which is private, and don't open a public issue before there is a
fix. Say the version, what you called and what you saw. Only the latest version is maintained.
