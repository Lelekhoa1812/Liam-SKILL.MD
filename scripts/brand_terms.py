#!/usr/bin/env python3
"""Brand-neutrality check shared by scripts/validate.py and the per-skill hygiene tests.

The forbidden words are stored only as SHA-256 hashes, so the list itself never
publishes the names it blocks. A term is normalised to lowercase words joined by
single spaces ("Acme-Widget Co" -> "acme widget co"); text is scanned for every run
of one to three consecutive words, both space-joined and run together, so the
text "acme widget" matches a term registered as "acmewidget". For the reverse
(text "acmewidget" against a two-word term), register both forms: --hash prints
the digest of each form.

REPO_HASHES: names of outside skill libraries, methodologies, their authors, and
private organisations. They must not appear in any tracked file.
SKILL_HASHES: REPO_HASHES plus the library owner's own handles, which may appear
in repository metadata (README, plugin manifest, site) but never inside skills/.

To add a term, append every digest this prints:
    python3 scripts/brand_terms.py --hash "<term>"
Standard library only.
"""
from __future__ import annotations

import argparse
import hashlib
import re
import sys
from pathlib import Path

REPO_HASHES = frozenset({
    "6e347238eb5efcb1c226e033c8aca5f333c5faeedf353766d9f265738b7f7c7b",
    "56fd8e09a5fb1647db687ad21c61de9ad4cbb4a00d8e38af687d3c71a3730f5c",
    "47edbc4def3e9f24dadb78b39756efb6e73758c6201d8cfe74a57d153d036ec8",
    "5707e8c73ebdf7309978e0896ae05c0fe2d1f5a484782fec554c431d6348cbda",
    "4cb520700a736a67470725d981250d597924510cecb87fd19da7e98ec878c7f2",
    "61bf9757eb71adf4d536f61425b7674c84257f1357749db6a560e136e09fb217",
    "b225390a8984c8de4206c746772ab5ef2abb0a02bcb043da10f6d41c274d1a02",
    "599853008653505aca7f0c8edf10eec8980cbd3255c6671ed0fb3178f1d047d8",
    "8a86636216d4ce45f98858509fe3967ccc384dc8b35fe3a3273374fb78d80eed",
    "6e33780019f1c814288f99dd57d626e5d800ceb19841bff0b16e6c3b6f998e00",
    "2c3ed92a47b462f093076757b9fcdbfaa171e8f3a4f37ee31e3207100815f503",
    "54dcd15a220059821f6c551558b45d75d4f6d0466b8212b3f8dc2ac5391082c4",
    "d7ea156e95d160c5f7428a332a695ee87ce4e811523718af66817ac2aec06c4d",
    "2b0dace83331ea86d2364f0a4c59fbc917612338a324ad8cf84183079686808f",
    "64c1d2e9654377e52ed79d50d7939816cf68f5d387548654e0d5f25d418fa52b",
    "754b113d548b44699cbba64d14b70753a3c33aa34c9c55236fbba06226f73d65",
    "7c017195306e3192487ce541f0f105da3b8e15d4c222d23e8cdc70b4044bb2ce",
    "b618269306c82a1526022ad1e60392d23d2775ecb480f06b0da81b6654790778",
    "393c8716a0e9a59793f6e7d028b615f9a33fb713e8867fef54aeeddd3c270757",
    "bf65266d0d8df3ad5d1b367f578e684433c4556c37548b6f5f37ce74923ee9c5",
    "b789244640919e9c7911efae4c68b0056e8d78920c1ef09306d91c1180cf3805",
    "8ec52c7df832fa28b56b04b2c165fdb041b31c1522545e594571706e282d6331",
    "3f3dd6a9ae2c11f0414d940b8bef6e82f45ad211d5a4e18f864706e8778dd9b8",
    "a7693920df21943c274ddb29fcb1219d0df2d143c57bd13a8780e1ef39f26d5a",
    "0a215561a73928c07f16f92e26c60520d5796028ff658baf2e12465ac74a3071",
    "8b3ed8af70bd3b1d283fdbd462a4bc22044c6d1877fac90ed56cf8d7e5c80423",
    "53679d11b7e78339f0411d7aefe0c32b61638cf2b2a02b28f62857ee7cf29900",
    "d32a5284305d57a919bf059c9fac0690eb5a254b9ceb179788df5a18e33ca233",
    "7171b73fae682f6d9ecd7f5df1e32181db261468c2819ee5f79f0bb55c83d700",
    "54c77fe64cebeb5a6c0d97c751e61d68049702d3ea0cd07843fdf61d3b0fc68b",
    "c2012f142bb50a921502ab994bdf41cf9d1e25296f153b952f8be86f0bc3aa22",
    "e925d2ba02b640f8a8d4fd4f8eeee62404d6903e19359b8aac32b8b7ea3bd47f",
    "ea0a75cd6b8a98f82c8a3653195644a3747f2201f7e1b63a8ce004d13818b76a",
    "81cb67c04a3a137d1b7049927d2b33fb72b2cb91812f1a20121e595c99fb4d4f",
    "eb2fb166e9a067fa2c6d8ddcb684f946bc917cf6410a289cdc68ee05062c98d8",
    "b7981efc2c57a373f0dd394720f6135e9f1b9c50e6b6a71bc5673744eb62eacd",
    "9d5924b994e44ce8f9377ff4c5fac81624a0d6cd93788f2c756fef5ab7062488",
    "8179a84a8d7d3a77133b50d358b9c121d62b0d8b4fe4576f1241d97f8c23bce9",
    "14eef001503f6b40ea64fec52fb3494b7808105eb3d183cc418954d1529354f0",
    "ddca3454fdf7c6c00a2df2a4f5779e40750cf6d081e3e0899062e51d15d26538",
    "8dfea9b5083b343a4ce6aec5c0a2ab901d0c91e39bf8bab994c8700218632ac3",
    "1c0cfe41d9cf53425baa5663f54433b99c8da1351a18fe7d221d1fbc59e86d10",
    "2fc444e37e86a2a458fcd21e2ada2607f6d0cd1932c0020d66e0c05f6a90abdf",
    "0b4b43383cb7279523a436284fde92494f3d3af4c471a5529b17eb8dc11ddeda",
    "befba88dea138ff065f7bf74c274b9b6ca80cbfb66555c8b2aff9fb5cc63e638",
    "2930ed63db3619c2e7b33c1c06779da629ab595c97d06b28f705fe3cd0d511c8",
    "e1278ed8c075d618a844b945eb348e64c86a48da5c04c9234da204e61f871ca0",
    "e0ce3d01e2bc0112bff1273961ba093c6d564e6f62fe595bd29d0bd2904fee80",
    "fe7ce386a360f417b3603b795adc70a6b7290502d28c24e7bdd7e1605f248e0b",
    "a81dfa68683cba27f085cdd2a89f211b88249820e942d40156fe9b9526b3f2f5",
})

SKILL_HASHES = REPO_HASHES | frozenset({
    "f73137d930c31d188d901d57d78c13c88458d61600d1355d28c8841d590a6d69",
    "b9e0f6c0625815fd20c532c1aa5a60b50b8e220ba6b34e74d832a77a4a02f441",
    "50b517833be6c821eb5079c12c4501435e8014913112154d8d911aebfe69257e",
    "a8d74863546e42bc051a2e2f8e406a4954aaac18badb6dcfe37f344c5fcc2de9",
})

MAX_WORDS = 3
_WORD = re.compile(r"[a-z0-9]+")


def normalise(term: str) -> str:
    return " ".join(_WORD.findall(term.lower()))


def digest(term: str) -> str:
    return hashlib.sha256(normalise(term).encode("utf-8")).hexdigest()


def find_terms(text: str, hashes: frozenset = REPO_HASHES) -> list[tuple[int, str]]:
    """Return (line number, matched text) for each forbidden term found."""
    hits: list[tuple[int, str]] = []
    for lineno, line in enumerate(text.splitlines(), 1):
        words = _WORD.findall(line.lower())
        for size in range(1, MAX_WORDS + 1):
            for start in range(len(words) - size + 1):
                chunk = words[start:start + size]
                for joined in {" ".join(chunk), "".join(chunk)}:
                    if hashlib.sha256(joined.encode("utf-8")).hexdigest() in hashes:
                        hits.append((lineno, " ".join(chunk)))
    return hits


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--hash", metavar="TERM", help="print the digest to add for TERM")
    parser.add_argument("--skill-scope", action="store_true", help="use SKILL_HASHES instead of REPO_HASHES")
    parser.add_argument("files", nargs="*", type=Path, help="files to scan; exit 1 if any term is found")
    args = parser.parse_args(argv)
    if args.hash:
        spaced = normalise(args.hash)
        for form in dict.fromkeys([spaced, spaced.replace(" ", "")]):
            print(digest(form))
        return 0
    hashes = SKILL_HASHES if args.skill_scope else REPO_HASHES
    found = 0
    for path in args.files:
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        for lineno, chunk in find_terms(text, hashes):
            print(f"{path}:{lineno}: forbidden name ({len(chunk.split())} word(s))")
            found += 1
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
