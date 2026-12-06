# File manifest - fbshare 4.0.0, review copy 23

Commit: (filled by whoever pushes this copy) (the hash of the pushed commit, added by whoever pushes this copy).

The tree hash is the sha256 of the 85 sorted "<sha256>  <path>" lines below: two spaces between the
hash and the path, one line per row, each ending with a newline, sorted by path. Recompute it from this
table and compare:

Tree hash: 48b240b4d9bf7aa08216a16b8e20e2d023cedae4cae565f7b6c78ce9b2da2d09

85 files.
Every shipped file with its SHA-256, one row per real file in the tree. This file itself is not listed:
its own hash cannot be inside itself. RELEASE.sig covers the installable files (fbshare/*.py, tests/*.py,
VERSION, README.md, config.example.json, .gitignore).

| file | bytes | sha256 |
|---|---|---|
| .gitignore | 178 | de8dbb07f9c881ef631ee7feb75ade7a2cae232320461f805f849d840608d1fb |
| CHANGELOG.md | 24521 | d0a29c2f12e45669afeb706b3318565094d97e18a6c108985dccb5cec66e8341 |
| README.md | 1909 | 7d3683af7b60afc9b62acb1e95368de19bdb4d7a22228ee963932bfcb1858b0d |
| VERSION | 6 | e1d49c569ae09b2ede16e2d83820a3809b35eb6c44c13ba9b5330598d6b8f43c |
| config.example.json | 591 | 0322686e57eeb65d1876eb02a9a86fe4179be8c25dc94d9ba567c6a0f11c8e35 |
| docs/audit_public.py | 18142 | 69a7733c1013544bb4a9c9183818a26f484b2a4ed58042052db0b9d562b39722 |
| docs/calibration.md | 7141 | 684c6baab578daa35a8d014836e2eb6ae22ec15c59b1cc880334c825f51d77d6 |
| docs/evidence.md | 9149 | 6dac68e0540de3a3065dc3a3ab48a08cb8e732bb20d3a5d1d0ea965637d489a0 |
| docs/gemini_prompts.md | 4004 | cadd69f95f037fb04a96c1b00412522ea2c92e2973b37b241304590f24877f05 |
| docs/guard_proof.md | 11688 | 590909e8a65041b34791f505fa9d7eac0bb521e85f7329c5ffa658633c0ac58b |
| docs/key_import.md | 3818 | 97d1d063c8208f73b349bcce447a846a873c3a1acaf938c187c1763f2eb9b09c |
| docs/known_fixes.md | 39854 | 7c25d6043c58fbeda8d42a8c440a076a1520ab39ef08bea63f0213e18c109b73 |
| docs/laptop_sequence.md | 11477 | b9a9ef34de291a414e48b25f651c9399564ff58d1c362595be91be51781b336a |
| docs/launcher.md | 2421 | 110564d491eab70336ab25b72e217ca75a1588bf2a652665abbef53b9888c40f |
| docs/make_tables.py | 6524 | accc869ceba0701b764f6c68887553a121bdf2a9d37bcb3e65be015db12c2cb6 |
| docs/open_items.md | 582 | a1d95e2f813e87e586db5473c68eb2e1ef1c9be82c7576942eb478edf2c981c4 |
| docs/remove_startup.md | 976 | ebd68f44d9a66ce91072193383dd0a5609347bdf97f6e252e6384961a2c4e0bd |
| docs/requests_table.md | 15504 | 7433503f71f68b426dc2e980e2a7c4f5ab9a6aaf70723a761d50f5f0b32c016d |
| docs/screen_criteria.md | 2226 | 98004310c9b8090f8e5da8105fcfe1482b74ee694e1e57dff598e7c1600a67f0 |
| docs/selfcheck.py | 2859 | a54050e7ea5945768c9a7f2a1a409c38e133ceb3674bd351748ebec2db3915cd |
| docs/test_list.md | 53107 | 5a20be76a270a7aba5ad222211f5517ad24c1ebc03ac75286a5b3ec5d1b93cf3 |
| fbshare/__init__.py | 567 | 087b5be672275022bde0d1dd28ba640dd097e6a776f2c596c6b13c999dc6f821 |
| fbshare/anchors.py | 6487 | e0a03ac194a32ba7c7c817f5dd59c7b8c40765357ea57c46ceb08a6e1e637838 |
| fbshare/appsettings.py | 5727 | b643411aaf92409edf122628741c095d39bd2d7acd9d3fc6e5d597b336a9c5b3 |
| fbshare/audit.py | 4150 | 1f558be71a8c072fb65ee72c8ab4648464ffa3eed7b61047813dbbfcd153ffaf |
| fbshare/behavior.py | 4772 | 649231a2c13923157433a0db213ebdbc4edb0131fe19beb3a1cb1a0857fe25fb |
| fbshare/bridge.py | 27465 | 544e942db1cb8f3e6b22edd0620d75572e102813c0e1a7f52f5047089d47cca2 |
| fbshare/browser.py | 3435 | 8cc8623bcf9cca9083906d3e0e2b040638d1548f11c4805c3e9799b7a161ac36 |
| fbshare/calibrate.py | 23200 | 6935fbdc02de17b48b05b4a7a6b681c82500c8f05c4557c2da28c9f1386bd653 |
| fbshare/capture.py | 3390 | e13f72b60592e13d76a9e66bbb6276bdf34790c8849107ad64f4b39bf00ac4b4 |
| fbshare/chrome.py | 4692 | b7d55ebdd128b5923e0dfde84dca4458b5e208a9d5800ef4d85034090057943f |
| fbshare/cmdsign.py | 3225 | 20f0724524a625cf3116fe24443982b95128db2acf907b665bd32b9471c229e4 |
| fbshare/config.py | 6390 | 62d4b1031895b549a6c41c53d6bea1aa290af1b32dfa2317941d0fee6d6e32ab |
| fbshare/driver.py | 31474 | 97b03cb82982d2d95243a281ef1148d2b6c10b4e22ab833c84dbe49b7364147a |
| fbshare/drywindows.py | 3123 | 1c9bc344d4be1244fabb0f3a27e74589a7820a96a0a31b1f3a5e2440b50cc141 |
| fbshare/gemini.py | 7518 | 5cddc90d6902fab6506d9a13097a5f9480e710ebf388c4baf0ef5ad8d2333c31 |
| fbshare/guards.py | 5094 | 970056fa42ad92d5f0903c2225a2917f5e0d48bf2b6188127125f00aab47e28f |
| fbshare/imagelogic.py | 4378 | c602c48e2a3fb5416c3064f281bbdbfed80cbca9ea36f97f18631517a109c498 |
| fbshare/import342.py | 4853 | 58c9178397ed568068d2c68e8237d863100d33e985ca4ef735d0145c7c654f4b |
| fbshare/keyimport.py | 2722 | 8224723c49b5a027357a8c88c64f616483f1914fefc75bc36d59136d27cd8571 |
| fbshare/machine.py | 8262 | 10576d66da510a4cdf4bf76a086e8e558b20b494f7f2a046bf4e976d46115851 |
| fbshare/main.py | 26100 | e55ccf5fd615b96c47f977ced37292a728b6aef38323e11aaedff9f69d954ca4 |
| fbshare/monitor.py | 3595 | 460845c73d17c42c404796d8723cc7bbd0bc0bc5bce11c437e4acd2c82a4a56d |
| fbshare/orderfile.py | 3637 | 261a83a2be5887a832c74e7b958c4dd5208ead7310b72dcb95323f3ab37e516f |
| fbshare/planner.py | 6157 | d832c5b8afe48b6882363f3638e26690164d9e35cbe2b13e64a79f40014a3c47 |
| fbshare/posturl.py | 4946 | 773595bdefddb61b3ca54c879c96c98e5f31a90a46357f6f2367738873685877 |
| fbshare/recorder.py | 25308 | dab15cf3e90ec6cb008f7679adb2170c6fbdc18d3dcb31240fc3588c8a9be867 |
| fbshare/rollback.py | 2770 | 9d051f428572127a8855503ff1c611efdc1b95d9bb204d253f2e4a18b61650f4 |
| fbshare/screencases.py | 4732 | adbb95ba729e94069dee6bf44e0dbb975b4768ef16bd62187d2f348f6062182e |
| fbshare/screens.py | 7564 | 34aeff5602b257d2d06f2905a5ac9a239e4b6657ab6baf5842629caf0c82771a |
| fbshare/secrets_store.py | 3255 | ea79c77afb671a6e6e1650bf2c570fc2c59d1010bb219cc1f1f58e64a150056e |
| fbshare/signing.py | 9380 | ac88339379ab73fa81c5e1a25123d2e5538963ae60c93e9cdc25329143721be3 |
| fbshare/status.py | 2610 | 03ba879ed1312dd460df7d9f4e1498a6d9d80253d3a0b5f1bf0defcd04f56dba |
| fbshare/store.py | 8709 | 508a084d44ba72dc999fee6d8abf313979877aa395f6b6b118b1a5c3294f1c62 |
| fbshare/updater.py | 10189 | b45f6dadd2e70090a6bf10fcb567990dee1db9b36003cb289d2b13f82cc8b3dd |
| fbshare/vision.py | 9090 | 8b8ec4458681dfbb8e4dd8da2c1b862e381e79e57ed279e01c3a24d5aa562ae5 |
| fbshare/winmouse.py | 10672 | 64c366e0100f0a1837dfa37d8297cd8e625ddfbc4ea1c52badcbfa8fc328cee2 |
| fbshare_update_to_4.cmd | 797 | fedbed87eae81c9aca013b474e70c979f666f41009aa899342ad02166b84f015 |
| tests/run_all.py | 3417 | 620bbcb728d63b40b2e4cfdb521d2b6d6c1444bcd0de28ed1917821edfbd4a60 |
| tests/test_adapters.py | 14903 | d1e549c1098fe27eacf775db2aac411f0cb79da8bdf0515067bc330266cbc84b |
| tests/test_copy10.py | 11796 | d57c2afdbe12ee731a278cf9f3c25d265efb3c3d4525c4ee417e77767b237c86 |
| tests/test_copy11.py | 14545 | cc6792d6c99fe9afbacca549566d5024003c65e9c0b99a3c573e5b3f90d6c43f |
| tests/test_copy12.py | 17118 | 0abc62339182cc737b8f6b661c6b7c18455093d10d5bf168bbf43a86ccf3c4fe |
| tests/test_copy13.py | 21275 | 0d06556151aae2057e64fb6f7967e421fa9897eeb98962061a763990152406e5 |
| tests/test_copy15.py | 4969 | 1960b069dc08afd6691370d2d9f7889a71e913c9a278fc0e5f4c727f2ea1d3cc |
| tests/test_copy16.py | 13206 | 1e0460b85d94d62ac2d0c899e01f377866b1c133817e4925d60b037c3ad66c21 |
| tests/test_copy17.py | 22339 | 382568d034bc0371ade497ab72b0ef3ea1665b61bf1e4f8d4d463c63dd36303a |
| tests/test_copy18.py | 15780 | 88becaa32db11fc46b56f01576b2aa6a07e20003c25fb758c68c90ebd9680303 |
| tests/test_copy19.py | 27881 | 3a3fb1fe479ab522f4e14a9e78989a739b2ef4e5b0390bfc34876775e2ea18da |
| tests/test_copy20.py | 6593 | ca26b98289b772edb73940a98cfbdf38a4f13272573b21a3c8963a5cc3fb9140 |
| tests/test_copy21.py | 7789 | 896f7a58e5e79c5fd689f981f3a0116814710f62f5a0a75b9540bd5a9292e5b0 |
| tests/test_copy22.py | 11641 | 728072afa132531d110e798c704d312720797ae1bc17b1de2191218c98135d35 |
| tests/test_copy23.py | 9744 | b0e71b3aedf5640e5b760c22bb9dd29b7fb0e55b5fa3309e8814fca4e35fddab |
| tests/test_copy6.py | 9740 | d0c38e4f59fdbcf82bb29be843dfa3ebf7851c8ddc68a158193d319d1ed4f6ac |
| tests/test_copy7.py | 7460 | daaf3d731a3be891debb6600a8861bb2c4526830aca6a78b0bfc816e57180be2 |
| tests/test_copy8.py | 9959 | 67438dad18ed4febb85ef436c423adea62517f49c8afaeb47ecd2cb973c83449 |
| tests/test_copy9.py | 7061 | 30ee18cc0d79d3d647af232f285833f2d832e00641d96875a10b5c7dfff5cdfe |
| tests/test_guards.py | 2933 | da896d7e4a61787d1f51289e2f8ea0561db7b508bcdadc9eb9ffbcdde7691b46 |
| tests/test_guards_proof.py | 11124 | e0fce7c0a7e5bcb89f40dc9956520d1c7cfe5813db62f1cbde6e7e6c774cfb05 |
| tests/test_machine_status.py | 7670 | 2a9d5cd493df25b5e8e40fca971f6dde96c14e037b0b99acf260d9b405f5c09e |
| tests/test_new_pieces.py | 21116 | eb8e5de74c5f2ba82b576e885a10ace654bfe6324943300a883b1509c90f9ba5 |
| tests/test_planner_behavior.py | 5616 | 51b0cf89270b3bc51342068e53799717dfdf518fbe18344448c11b5cdb2b90e5 |
| tests/test_requests_extra.py | 15455 | 1768708cced4945092a0f0e94e9e9337a2b959b26fb01d544f3b3b3f3a80301d |
| tests/test_store.py | 4559 | 1aeaa1dc30c6a9f5726aef1082c45671e57d3362181de0af1eb51e7a73e87503 |
| tests/test_vision_image.py | 7174 | 92d40833c36ea8e458fb56fff7592f60dedac1e1f43d7a3bd4ea4607b56b0ac0 |
