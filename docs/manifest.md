# File manifest - fbshare 4.0.0, review copy 12b

Commit: (filled by whoever pushes this copy) (the hash of the pushed commit, added by whoever pushes this copy).

The tree hash is the sha256 of the 78 sorted "<sha256>  <path>" lines below: two spaces between the
hash and the path, one line per row, each ending with a newline, sorted by path. Recompute it from this
table and compare:

Tree hash: cb0a2e4ecadcba240501aa7ffe4b8530bd684a1c45f45676201b961e373586f6

78 files.
Every shipped file with its SHA-256, one row per real file in the tree. This file itself is not listed:
its own hash cannot be inside itself. RELEASE.sig covers the installable files (fbshare/*.py, tests/*.py,
VERSION, README.md, config.example.json, .gitignore).

| file | bytes | sha256 |
|---|---|---|
| .gitignore | 178 | de8dbb07f9c881ef631ee7feb75ade7a2cae232320461f805f849d840608d1fb |
| CHANGELOG.md | 10071 | b4ba5c45c0d94f43c0b4559204c75c9cffcc025d2d60143b685f1a873962634d |
| README.md | 1674 | d9287f9b91d395568945ce27281c216cfce5436491eb83bd3c7669b936074e73 |
| VERSION | 6 | e1d49c569ae09b2ede16e2d83820a3809b35eb6c44c13ba9b5330598d6b8f43c |
| config.example.json | 591 | 0322686e57eeb65d1876eb02a9a86fe4179be8c25dc94d9ba567c6a0f11c8e35 |
| docs/audit_public.py | 18142 | 69a7733c1013544bb4a9c9183818a26f484b2a4ed58042052db0b9d562b39722 |
| docs/calibration.md | 3967 | 383ef9530dfe6926e1ad8d42bbc1b2dd4545ca9eac422de3c390bf4f8b715d78 |
| docs/evidence.md | 6962 | 38f47750fb2556d45a7b82c6d9e9f2c58c7acff31dd7875f7d59d1e27480ec02 |
| docs/gemini_prompts.md | 3276 | 5da4d971d52efc1efca0e65e16e3105b9657d53d27fdbf715f6fc4a5565474c3 |
| docs/guard_proof.md | 7184 | 291d05e6b8eb07c8640389a3a65799ddaa0240041a8cded501f8549ce56994d9 |
| docs/key_import.md | 3818 | 97d1d063c8208f73b349bcce447a846a873c3a1acaf938c187c1763f2eb9b09c |
| docs/known_fixes.md | 22479 | f38d9b1d9e95025a0b720133588dcbdd4c6a888842a9884eae0093c4bc79e424 |
| docs/laptop_sequence.md | 8138 | 43aa1111ea4ee42b5e60724f08391c243453847b8406f9427acb2fb9ae250317 |
| docs/launcher.md | 2421 | 110564d491eab70336ab25b72e217ca75a1588bf2a652665abbef53b9888c40f |
| docs/make_tables.py | 6158 | 6a409245edbe0fc4f1eb5de1aaf79f383a1310483de9e44c0a7cf8643c03834a |
| docs/open_items.md | 582 | a1d95e2f813e87e586db5473c68eb2e1ef1c9be82c7576942eb478edf2c981c4 |
| docs/remove_startup.md | 976 | ebd68f44d9a66ce91072193383dd0a5609347bdf97f6e252e6384961a2c4e0bd |
| docs/requests_table.md | 15343 | 5a9ce2342dcdde76045f94b8e78776f8ed7bab0ce106b6acdbdc496c3936f08a |
| docs/screen_criteria.md | 2226 | 98004310c9b8090f8e5da8105fcfe1482b74ee694e1e57dff598e7c1600a67f0 |
| docs/selfcheck.py | 2859 | a54050e7ea5945768c9a7f2a1a409c38e133ceb3674bd351748ebec2db3915cd |
| docs/test_list.md | 35080 | da91f970464b47039b25fcd7c7d8c82871f938acb2cc3051296f86c5fc8ad35c |
| fbshare/__init__.py | 389 | ee59519069cef28fd14078aeb5529dc677ced9180145d40c1d9a16a131ede4c0 |
| fbshare/anchors.py | 5271 | 1e04e51d77d7008e377fae9ac1510fa843def7fac0115586272cb98ece2f479a |
| fbshare/appsettings.py | 4559 | 0124a64183f90e30e16a3ed3a98b2d2fd558a023669fa368151227322bf16782 |
| fbshare/audit.py | 4150 | 1f558be71a8c072fb65ee72c8ab4648464ffa3eed7b61047813dbbfcd153ffaf |
| fbshare/behavior.py | 4772 | 649231a2c13923157433a0db213ebdbc4edb0131fe19beb3a1cb1a0857fe25fb |
| fbshare/bridge.py | 27465 | 544e942db1cb8f3e6b22edd0620d75572e102813c0e1a7f52f5047089d47cca2 |
| fbshare/browser.py | 3435 | 8cc8623bcf9cca9083906d3e0e2b040638d1548f11c4805c3e9799b7a161ac36 |
| fbshare/calibrate.py | 13072 | 7bf2c78807fab76f8cbe2ac7ab05b63b77c1e7baed914a034d525566af326319 |
| fbshare/capture.py | 3390 | e13f72b60592e13d76a9e66bbb6276bdf34790c8849107ad64f4b39bf00ac4b4 |
| fbshare/chrome.py | 4692 | b7d55ebdd128b5923e0dfde84dca4458b5e208a9d5800ef4d85034090057943f |
| fbshare/cmdsign.py | 3225 | 20f0724524a625cf3116fe24443982b95128db2acf907b665bd32b9471c229e4 |
| fbshare/config.py | 6390 | 62d4b1031895b549a6c41c53d6bea1aa290af1b32dfa2317941d0fee6d6e32ab |
| fbshare/driver.py | 23368 | 42a1f51bc2f6d38257ee8e13b9f17faebe9911f0dc89845ad22431742829fec7 |
| fbshare/drywindows.py | 3123 | 1c9bc344d4be1244fabb0f3a27e74589a7820a96a0a31b1f3a5e2440b50cc141 |
| fbshare/gemini.py | 5845 | eddff3c371b27e7001dbd1b203a03387f09eb30d6da3e3fa3f7aedf36b0c10a1 |
| fbshare/guards.py | 4278 | ac70a93ad5f0dc06195ae64b0df40126390854c5bdeb31d7907b6f0b7fbbc1ff |
| fbshare/imagelogic.py | 4021 | 495deaec47c6c294a4b9a1846497330d197407416382bf6c15aada53ac52bc13 |
| fbshare/import342.py | 4853 | 58c9178397ed568068d2c68e8237d863100d33e985ca4ef735d0145c7c654f4b |
| fbshare/keyimport.py | 2722 | 8224723c49b5a027357a8c88c64f616483f1914fefc75bc36d59136d27cd8571 |
| fbshare/machine.py | 6646 | ca024f59e4b524de13f271e6ad8f26d8d8608be2bf2ac911b1447c9223ed886b |
| fbshare/main.py | 22845 | bb6bd5c38968b3351d73037300c53bea3c90b3b3dc363373880fc8c0cc0c2a31 |
| fbshare/monitor.py | 3595 | 460845c73d17c42c404796d8723cc7bbd0bc0bc5bce11c437e4acd2c82a4a56d |
| fbshare/orderfile.py | 3637 | 261a83a2be5887a832c74e7b958c4dd5208ead7310b72dcb95323f3ab37e516f |
| fbshare/planner.py | 6157 | d832c5b8afe48b6882363f3638e26690164d9e35cbe2b13e64a79f40014a3c47 |
| fbshare/posturl.py | 4946 | 773595bdefddb61b3ca54c879c96c98e5f31a90a46357f6f2367738873685877 |
| fbshare/recorder.py | 25308 | dab15cf3e90ec6cb008f7679adb2170c6fbdc18d3dcb31240fc3588c8a9be867 |
| fbshare/rollback.py | 2770 | 9d051f428572127a8855503ff1c611efdc1b95d9bb204d253f2e4a18b61650f4 |
| fbshare/screencases.py | 4732 | adbb95ba729e94069dee6bf44e0dbb975b4768ef16bd62187d2f348f6062182e |
| fbshare/screens.py | 6735 | 1f0ba87f4e08b1671c65bf48711956b11543a032c2a5d6d1b72dc399032ea3d8 |
| fbshare/secrets_store.py | 3255 | ea79c77afb671a6e6e1650bf2c570fc2c59d1010bb219cc1f1f58e64a150056e |
| fbshare/signing.py | 9380 | ac88339379ab73fa81c5e1a25123d2e5538963ae60c93e9cdc25329143721be3 |
| fbshare/status.py | 2610 | 03ba879ed1312dd460df7d9f4e1498a6d9d80253d3a0b5f1bf0defcd04f56dba |
| fbshare/store.py | 8694 | 949f6daf577e5e60d324d5392995a41979d96a771b16724df93d0673ded674de |
| fbshare/updater.py | 10189 | b45f6dadd2e70090a6bf10fcb567990dee1db9b36003cb289d2b13f82cc8b3dd |
| fbshare/vision.py | 4917 | 3f1b5e41c83b3ac814910bb26e3545c32428c253c1c6687a62c67d63cf4687f3 |
| fbshare/winmouse.py | 5953 | 92bb7929ec29188cb54a88387a831edaa9486469ee591fa4b6209ae3cbc69172 |
| fbshare_update_to_4.cmd | 797 | fedbed87eae81c9aca013b474e70c979f666f41009aa899342ad02166b84f015 |
| tests/run_all.py | 3417 | 620bbcb728d63b40b2e4cfdb521d2b6d6c1444bcd0de28ed1917821edfbd4a60 |
| tests/test_adapters.py | 14646 | 81d58b99b9bafe6d9362f20d51ab365ab51ff826a552083472c311774cc95b37 |
| tests/test_copy10.py | 11448 | 0518008dfcec34a336564c4aeb4b777ef73c17dc1b993152013374710c9354ac |
| tests/test_copy11.py | 14545 | cc6792d6c99fe9afbacca549566d5024003c65e9c0b99a3c573e5b3f90d6c43f |
| tests/test_copy12.py | 17094 | fd5ff8e989010fbb961c7a6f3c10262a2fc0f8e4aa8e0a74766543e2147b7edf |
| tests/test_copy13.py | 20918 | 8029e3cc09b47a11be52c1f32ebf0817137261219cf87419df97154f7584fe79 |
| tests/test_copy15.py | 4969 | 1960b069dc08afd6691370d2d9f7889a71e913c9a278fc0e5f4c727f2ea1d3cc |
| tests/test_copy16.py | 12999 | c53f815027d5af7e2f7020c99d60f6375a23743c697c24d8e42a9204debfa321 |
| tests/test_copy6.py | 9267 | 948a6801f895f1d67cf3f2d5ea8e0186708378b6eab036e5ed09f926348b132a |
| tests/test_copy7.py | 7460 | daaf3d731a3be891debb6600a8861bb2c4526830aca6a78b0bfc816e57180be2 |
| tests/test_copy8.py | 9959 | 67438dad18ed4febb85ef436c423adea62517f49c8afaeb47ecd2cb973c83449 |
| tests/test_copy9.py | 7061 | 30ee18cc0d79d3d647af232f285833f2d832e00641d96875a10b5c7dfff5cdfe |
| tests/test_guards.py | 2933 | da896d7e4a61787d1f51289e2f8ea0561db7b508bcdadc9eb9ffbcdde7691b46 |
| tests/test_guards_proof.py | 11124 | e0fce7c0a7e5bcb89f40dc9956520d1c7cfe5813db62f1cbde6e7e6c774cfb05 |
| tests/test_machine_status.py | 7635 | 913f86938036c93c5e59b8cf90bbdc55468cbb279384844780ebb0915d2d40ff |
| tests/test_new_pieces.py | 20897 | 46e16c4a7c440aedf7a324cc7404a10576d8d4ac2cdb4f95ce7ec9ac89da9562 |
| tests/test_planner_behavior.py | 5616 | 51b0cf89270b3bc51342068e53799717dfdf518fbe18344448c11b5cdb2b90e5 |
| tests/test_requests_extra.py | 15360 | aa5a493e8fe75598f980490bc0589a17f746dfea750f321a57849f95932eef54 |
| tests/test_store.py | 4559 | 1aeaa1dc30c6a9f5726aef1082c45671e57d3362181de0af1eb51e7a73e87503 |
| tests/test_vision_image.py | 7056 | 92b708e5256e3353338d2f734063902a59cee8bb70ed8d29b8a34976ab470a62 |
