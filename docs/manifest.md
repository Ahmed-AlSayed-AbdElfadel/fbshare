# File manifest - fbshare 4.0.0, review copy 10

Commit: (filled by whoever pushes this copy) (the hash of the pushed commit, added by whoever pushes this copy).

The tree hash is the sha256 of the 72 sorted "<sha256>  <path>" lines below: two spaces between the
hash and the path, one line per row, each ending with a newline, sorted by path. Recompute it from this
table and compare:

Tree hash: b2ef092a95e10f6686864b17be049d7223519078cf938c0b9ae86222dd4779f8

72 files.
Every shipped file with its SHA-256, one row per real file in the tree. This file itself is not listed:
its own hash cannot be inside itself. RELEASE.sig covers the installable files (fbshare/*.py, tests/*.py,
VERSION, README.md, config.example.json, .gitignore).

| file | bytes | sha256 |
|---|---|---|
| .gitignore | 178 | de8dbb07f9c881ef631ee7feb75ade7a2cae232320461f805f849d840608d1fb |
| CHANGELOG.md | 3437 | d058c7f50e4f05fccd3591b4d8dfe51b30b324037bd6fd0c78896a154ec6e501 |
| README.md | 1144 | a3e76c75100888dda4d4003ae32d5a5267cf04d2728cd2f660bee52f609ee5e9 |
| VERSION | 6 | e1d49c569ae09b2ede16e2d83820a3809b35eb6c44c13ba9b5330598d6b8f43c |
| config.example.json | 304 | 76ba407f631943c3ed6e78570f7882e3902575df8c7f53a0d427adaa5da58d2b |
| docs/audit_public.py | 17528 | d19a4fc697b6a673039c6b64770080ebe28532edd443d0b4d199fd9dc44d2895 |
| docs/calibration.md | 2396 | 7f594af14170cf7a2d88d7285292fc1a90772ae45b7f836f301fb492809b2735 |
| docs/evidence.md | 4996 | dbb51eea7e2bb858aa8498578d226df43f64bac9b26c5dd57c1ec8514bf8ea46 |
| docs/gemini_prompts.md | 2550 | ea53ccc2b75dfa2ef3c95728f0a6f07ed64e8337f964875e62b547ac7e8fdad0 |
| docs/guard_proof.md | 3678 | a1bf61219c5006a090e65b8f2c6d8b28497694b7816a19f47cc5f845c2f98180 |
| docs/key_import.md | 3818 | 97d1d063c8208f73b349bcce447a846a873c3a1acaf938c187c1763f2eb9b09c |
| docs/known_fixes.md | 8946 | e2b74e49906efc3e657bc32153b66db138d20012cfe82dfe5ab284b9f980016d |
| docs/laptop_sequence.md | 6027 | 8b5e7b2c8aecba52c73be712ecbe38c009d8a265f012d8ae7e60bd9f65a86172 |
| docs/launcher.md | 2421 | 110564d491eab70336ab25b72e217ca75a1588bf2a652665abbef53b9888c40f |
| docs/make_tables.py | 6156 | f697db4063f41520ca1e454086fa4a53b8ff78caafa02c5d9550a8074e9df77d |
| docs/open_items.md | 582 | a1d95e2f813e87e586db5473c68eb2e1ef1c9be82c7576942eb478edf2c981c4 |
| docs/remove_startup.md | 976 | ebd68f44d9a66ce91072193383dd0a5609347bdf97f6e252e6384961a2c4e0bd |
| docs/requests_table.md | 14307 | ba6839988705f4f96be1df3289795e2f58eb9dae4c117f86a22e3816c07a2c38 |
| docs/screen_criteria.md | 1411 | cda706a7f6229b0cd817e5c481c3722300134ccc9a9d2a28fcb09955be80c316 |
| docs/selfcheck.py | 2859 | a54050e7ea5945768c9a7f2a1a409c38e133ceb3674bd351748ebec2db3915cd |
| docs/test_list.md | 23237 | da5bc3b1e0c3aba7273569e375d3c98c1fb327462555cfc0193a005bd2bbac13 |
| fbshare/__init__.py | 389 | ee59519069cef28fd14078aeb5529dc677ced9180145d40c1d9a16a131ede4c0 |
| fbshare/anchors.py | 3814 | 163fc8935dc2b991f5fa3b13cb7fede9d621c8d55aa8d90ed2210661c49aa963 |
| fbshare/appsettings.py | 4559 | 0124a64183f90e30e16a3ed3a98b2d2fd558a023669fa368151227322bf16782 |
| fbshare/audit.py | 4150 | 1f558be71a8c072fb65ee72c8ab4648464ffa3eed7b61047813dbbfcd153ffaf |
| fbshare/behavior.py | 4772 | 649231a2c13923157433a0db213ebdbc4edb0131fe19beb3a1cb1a0857fe25fb |
| fbshare/bridge.py | 27465 | 544e942db1cb8f3e6b22edd0620d75572e102813c0e1a7f52f5047089d47cca2 |
| fbshare/browser.py | 3194 | ae2ea8a004aa49729e728d9747d31fcac4fd48f484e73f19db1e520a9d5356f0 |
| fbshare/calibrate.py | 7527 | 5c75241846c0d1f826dc1cea4a04cc1ab1f2510c27ab88f271f74db57003faec |
| fbshare/capture.py | 3390 | e13f72b60592e13d76a9e66bbb6276bdf34790c8849107ad64f4b39bf00ac4b4 |
| fbshare/chrome.py | 4692 | b7d55ebdd128b5923e0dfde84dca4458b5e208a9d5800ef4d85034090057943f |
| fbshare/cmdsign.py | 3225 | 20f0724524a625cf3116fe24443982b95128db2acf907b665bd32b9471c229e4 |
| fbshare/config.py | 6390 | 62d4b1031895b549a6c41c53d6bea1aa290af1b32dfa2317941d0fee6d6e32ab |
| fbshare/driver.py | 16583 | c73343a15790e31e24cad05f40c0d46fc9f730e72baf2825202f262a8606474b |
| fbshare/drywindows.py | 3123 | 1c9bc344d4be1244fabb0f3a27e74589a7820a96a0a31b1f3a5e2440b50cc141 |
| fbshare/gemini.py | 5845 | eddff3c371b27e7001dbd1b203a03387f09eb30d6da3e3fa3f7aedf36b0c10a1 |
| fbshare/guards.py | 4278 | ac70a93ad5f0dc06195ae64b0df40126390854c5bdeb31d7907b6f0b7fbbc1ff |
| fbshare/imagelogic.py | 2550 | 58c483ebdec8998500970aef036959b3cb3bfc382eba00280f5ac18a3a4f1a67 |
| fbshare/import342.py | 4853 | 58c9178397ed568068d2c68e8237d863100d33e985ca4ef735d0145c7c654f4b |
| fbshare/keyimport.py | 2722 | 8224723c49b5a027357a8c88c64f616483f1914fefc75bc36d59136d27cd8571 |
| fbshare/machine.py | 6134 | 013eaa2363a9c608359b2c016f4b3f3ed0b9fc5f09933aa41cc8a5970885337d |
| fbshare/main.py | 21765 | fdcd7beb3af125bd197d6204d50320cc4a037c2aa0fe16e3a486cb66c63a365b |
| fbshare/monitor.py | 3595 | 460845c73d17c42c404796d8723cc7bbd0bc0bc5bce11c437e4acd2c82a4a56d |
| fbshare/orderfile.py | 3637 | 261a83a2be5887a832c74e7b958c4dd5208ead7310b72dcb95323f3ab37e516f |
| fbshare/planner.py | 4362 | 43e9f38acb028a72f4e6384b00f6e519d667ed7972710b88af3072b1148723e4 |
| fbshare/recorder.py | 25308 | dab15cf3e90ec6cb008f7679adb2170c6fbdc18d3dcb31240fc3588c8a9be867 |
| fbshare/rollback.py | 2770 | 9d051f428572127a8855503ff1c611efdc1b95d9bb204d253f2e4a18b61650f4 |
| fbshare/screencases.py | 3305 | ab3981f8bec8d842dda6602286828a18181b32c5ff76e0a915e7c2215ad90d55 |
| fbshare/screens.py | 4543 | 05a5a6cb49e650021c6b8928adfca3411ca050ab16b4d82e96f975c55239f6d4 |
| fbshare/secrets_store.py | 3255 | ea79c77afb671a6e6e1650bf2c570fc2c59d1010bb219cc1f1f58e64a150056e |
| fbshare/signing.py | 9380 | ac88339379ab73fa81c5e1a25123d2e5538963ae60c93e9cdc25329143721be3 |
| fbshare/status.py | 2610 | 03ba879ed1312dd460df7d9f4e1498a6d9d80253d3a0b5f1bf0defcd04f56dba |
| fbshare/store.py | 8694 | 949f6daf577e5e60d324d5392995a41979d96a771b16724df93d0673ded674de |
| fbshare/updater.py | 10189 | b45f6dadd2e70090a6bf10fcb567990dee1db9b36003cb289d2b13f82cc8b3dd |
| fbshare/vision.py | 4917 | 3f1b5e41c83b3ac814910bb26e3545c32428c253c1c6687a62c67d63cf4687f3 |
| fbshare/winmouse.py | 5953 | 92bb7929ec29188cb54a88387a831edaa9486469ee591fa4b6209ae3cbc69172 |
| fbshare_update_to_4.cmd | 797 | fedbed87eae81c9aca013b474e70c979f666f41009aa899342ad02166b84f015 |
| tests/run_all.py | 3417 | 620bbcb728d63b40b2e4cfdb521d2b6d6c1444bcd0de28ed1917821edfbd4a60 |
| tests/test_adapters.py | 14548 | d422c833bdb25ae8d980018fd943d0c1db6d8af3157c4abd422b230ac714cd4d |
| tests/test_copy10.py | 11350 | 46b5818fe7e2a546a28ed36222ba5494fd2d03a4f618ba8efaecd513c7123fa5 |
| tests/test_copy6.py | 9169 | 7478810b16e8e0930d8fbd930a09c00666fad1d44077caebb295a60160ccb6a8 |
| tests/test_copy7.py | 7358 | 0b1470e58771a47a44bb2bc85a4944eb0882682ab7f03b8d6b1a55b2f987f339 |
| tests/test_copy8.py | 9959 | 67438dad18ed4febb85ef436c423adea62517f49c8afaeb47ecd2cb973c83449 |
| tests/test_copy9.py | 7061 | 30ee18cc0d79d3d647af232f285833f2d832e00641d96875a10b5c7dfff5cdfe |
| tests/test_guards.py | 2933 | da896d7e4a61787d1f51289e2f8ea0561db7b508bcdadc9eb9ffbcdde7691b46 |
| tests/test_guards_proof.py | 11124 | e0fce7c0a7e5bcb89f40dc9956520d1c7cfe5813db62f1cbde6e7e6c774cfb05 |
| tests/test_machine_status.py | 7626 | b72959f4040a5be14a45ac5c08961444c4dc73873f5ad669b26fa8cceed636a9 |
| tests/test_new_pieces.py | 20095 | 4688c8b6c632396e9ed87707df537eb38c2542c853386f78c77e34a43a573a1e |
| tests/test_planner_behavior.py | 5616 | 51b0cf89270b3bc51342068e53799717dfdf518fbe18344448c11b5cdb2b90e5 |
| tests/test_requests_extra.py | 14119 | dc917755a47c845b94510a02be9003909bcd2385dcc99486264373ab9682b18a |
| tests/test_store.py | 4559 | 1aeaa1dc30c6a9f5726aef1082c45671e57d3362181de0af1eb51e7a73e87503 |
| tests/test_vision_image.py | 7056 | 92b708e5256e3353338d2f734063902a59cee8bb70ed8d29b8a34976ab470a62 |
