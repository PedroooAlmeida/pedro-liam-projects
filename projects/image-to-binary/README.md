# Image to binary

A small, offline CLI that turns an image file into a **one-way SHA-256 fingerprint** suitable for use as a password value. Requires Python 3.9+; no dependencies or installation.

## Run

From this folder:

```sh
./image-to-binary /path/to/original-image.png
```

The output is exactly **256 `0`/`1` characters**, including leading zeroes, followed by one newline. The newline is a text-output terminator, not part of the password. There are no labels, filenames, timestamps, or random values in the output.

For a shorter representation of the same digest:

```sh
./image-to-binary /path/to/original-image.png --format base64
```

This produces 43 URL-safe Base64 characters (letters, digits, `-`, and `_`), with no padding. It represents the same 256 digest bits, but is a different password string. A site's password length and character rules still apply.

Save to a new file:

```sh
./image-to-binary /path/to/original-image.png -o password.txt
```

Existing output files are refused. On macOS/Linux, newly created output files allow only their owner to read and write them. Direct shell redirection (`>`) does not provide these protections.

Alternatively, run `python3 image_to_binary.py ...`. Use `--help` for all options.

## Stability and password use

- **Identical input bytes + the same output format = identical output**, across runs, filenames, folders, and machines. Modification timestamps do not matter.
- The tool hashes the original file bytes, including any embedded metadata. It does not resize, decode, or modify the image. Any nonempty regular file is accepted; image content is not validated.
- Re-saving, cropping, recompressing, or changing embedded metadata can change the result even if the image looks identical. Keep an unchanged backup of the original. Uploading through an app that transforms images can also change it.
- SHA-256 is one-way; there is no image reconstruction or reverse command. This is a fingerprint, not a dump of every bit in the original file.
- **The original image is the secret.** Anyone with an exact copy can reproduce the password. A public or easily guessed image is a poor source; hashing does not add secrecy to it.
- This tool has no site-specific input. Using the same image and format for multiple accounts reuses the same password. Use a separate private image per account or use a password manager to generate and store independent passwords.
- Conversion is entirely local and makes no network requests. The tool only writes a file when `--output` is supplied.

## Verify

```sh
python3 -m unittest discover -s tests -v
```

Tests check a known SHA-256 vector, repeated conversion of a PNG, renamed copies, changed bytes, both output formats, input errors, and safe output handling.
