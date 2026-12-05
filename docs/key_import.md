# The Gemini key: how it moves from 3.4.2 into 4.0.0

Rio's condition 3 of copy 8. One chain, no step that can print the key.

## Who runs it

Ahmed, on the laptop, in the 4.0.0 folder, once, after the program is in place. Nobody else needs to run it, and
nobody needs to type the key again if the 3.4.2 install already has it.

```
py -m fbshare.main import-key
```

`import-key` with no argument reads the default source, `%USERPROFILE%\.fbshare_gemini.key`. A different file is
named explicitly:

```
py -m fbshare.main import-key --from "C:\path\to\config.json"
```

## What it reads

Three sources, in this order of preference, chosen by what the path looks like:

| source | what it is | `kind` printed |
|---|---|---|
| `%USERPROFILE%\.fbshare_gemini.key` | the 3.4.2 key file: DPAPI-encrypted for the Windows user, may hold several keys one per line (the primary is first) | `keyfile` |
| a `.json` file that kept the key inline | an older setup: the key under `gemini_api_key`, `api_key`, `gemini_key`, `vision_key` or `key`, at the top level or one level down | `json` |
| any other file | a plain text file with the key on its first line, for an old copy that has to be migrated | `text` |

A missing file, an unreadable file, a JSON with no key and a text file with no usable first line are refused with a
fixed reason (`source_not_found`, `source_unreadable`, `no_key_in_json`, `no_key_in_file`) and the source path. The
refusal names no part of the file's contents.

## What it stores

The key goes into the 4.0.0 store, `%USERPROFILE%\.fbshare_gemini.key`, encrypted with Windows DPAPI
(`CryptProtectData`) for the current Windows user, file mode 0600 where the filesystem allows it. Only that Windows
user on that machine can decrypt it. The store may hold more than one key, one per line, primary first, so a second
project's key can be added without losing the first.

On a non-Windows machine (this is how the simulator tests run) the same function writes a `DEV:`-prefixed,
reversed copy instead. That path is obfuscation, not encryption, it is named that way in the code, and it never
runs on the laptop.

## What it prints

One line, and nothing else:

```
key imported from .fbshare_gemini.key (keyfile, 39 characters). It is stored encrypted for this Windows user and is not printed.
check it with: py -m fbshare.main models-check
```

Source: the file name only, never the full path contents. Kind: `keyfile`, `json` or `text`. Count: the number of
characters, which tells Ahmed the whole key arrived and tells nobody what it is. `models-check` then asks the model
service whether the stored key works, which is the only real proof the key is good.

## What it never does

The key never appears in chat, in a plain file, in a log, in the monitoring feed, in a Telegram message, in a
screenshot or in `config.json`. The importer has no code path that prints it: `keyimport.import_key` returns a dict
of `source`, `kind`, `saved` and `chars`, and `main.cmd_import_key` prints those fields. The key is read, handed
straight to the DPAPI store, and dropped.

The key comes from the secure vault. It is never typed in chat and never pasted into a message; if the vault holds
it, the vault is the only place it is read from.

## The test that proves it

`tests/test_copy8.py::TImportPrivacy`

* the returned dict is searched for the key and for every 8-character run of it, and must contain neither;
* the printed line of `py -m fbshare.main import-key` is searched the same way, and must contain neither;
* the printed line must still say the character count and that the key is not printed, so the test cannot pass by
  printing nothing at all.

`tests/test_copy7.py::TKeyImport` covers the four ways the import can end: a JSON source, a JSON without a key, a
missing file, and a plain text file.
