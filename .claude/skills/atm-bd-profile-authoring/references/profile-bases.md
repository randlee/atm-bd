---
name: profile-bases
anchors: [ANC-054, ANC-055, ANC-057, ANC-058, ANC-059, ANC-106, ANC-107, ANC-116, ANC-117, ANC-118, ANC-119, ANC-120, ANC-121, ANC-124, ANC-126]
author: "profile/base author"
reader: "atm-bd installer and consumers of supplied files"
extension: "declare a base on a profile; put shared files in that base"
facts:
  ANC-054: "When a profile declares a profile-base, atm-bd install must write the formula and template files that the profile-base provides to .atm-bd/<profile-base>/ and not to .atm-bd/<profile>/."
  ANC-055: "atm-bd lint must report a conflict when two profiles, or a profile and its profile-base, both provide a file at the same installed path."
  ANC-057: "atm-bd install must record a checksum for each formula file and template file it writes under .atm-bd/."
  ANC-058: "When atm-bd install installs a profile that declares a profile-base, it must also install that profile-base's formula and template files."
  ANC-059: "After atm-bd install has installed two profiles that declare the same profile-base, the repository must contain exactly one copy of each formula and template file that the profile-base provides."
  ANC-106: "Before atm-bd install replaces an installed file that was edited after atm-bd install wrote it, atm-bd install must print a warning that names that file."
  ANC-107: "When run with its force option (--force or an equivalent flag), atm-bd install must replace installed files that were edited after atm-bd install wrote them."
  ANC-116: "A profile that has a profile-base must declare it with base = \"<profile-base>\" in its profile.toml."
  ANC-117: "atm-bd must write the profile-base whenever it installs or upgrades a profile that uses that profile-base."
  ANC-118: "atm-bd must upgrade all profiles that share a profile-base together and must not upgrade one of them separately, whether on a computer or in a repository."
  ANC-119: "atm-bd install must allow a repository to have either one or several of the profiles that share a profile-base installed."
  ANC-120: "When atm-bd uninstalls a profile, it must keep the files of that profile's profile-base while another installed profile in the repository declares the same profile-base."
  ANC-121: "A repository must contain only a single set of a profile's formula and template files, not one set per harness folder."
  ANC-124: "Formula and template files that atm-bd install writes under .atm-bd/ must be tracked by git in the repository so they can be committed."
  ANC-126: "atm-bd install must overwrite an installed file that was edited after installation only when run with --force or an equivalent option."
---

# Profile bases

A profile base supplies files shared by profiles. The front matter is the authority for the placement, reader and extension facts for this class.

ANC-120 is deferred until an uninstall command exists; see the approved file-reorganization plan.
