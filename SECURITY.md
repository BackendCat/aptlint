# Security

aptlint reads files that its user made. It writes nothing and uses no network. A report is wanted for:

- an index that is taken though it breaks a rule in [docs/guarantees.md](docs/guarantees.md), above all if APT then reads something else than what stands there;
- status 0 for something that wasn't read to its end;
- a text from an index or the name of a file that changes what a terminal shows;
- a definition in [specs/](specs/Lib.antt) that isn't what [the grammar](specs/grammar.md) says, or a theorem that is empty.

Not a vulnerability: that a file which is made for it takes long or needs much memory. Tell us all the same.

Please use "Report a vulnerability" on the Security tab of the repository, which is private, and don't open a public issue before there is a
fix. Say the version, what you called and what you saw. Only the latest version is maintained.
