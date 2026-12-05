# Gemini prompts used by fbshare 4.0.0 (verbatim)

Every call is one HTTP request to
`https://generativelanguage.googleapis.com/v1beta/models/<model>:generateContent`
with the key from the DPAPI store. Temperature 0. No conversation history. The key is never logged.

## 1. Locate a control (the only prompt that returns a position)
Images: (1) the current screen, (2) a crop of the calibrated box as the reference.

> You are looking at a screenshot of a desktop browser. Image 1 is the current screen. Image 2 is a small reference picture of the exact control to find. Find the control named '<TARGET>' in image 1. Answer with ONE json object and nothing else: {"element": "<short name>", "x": <int pixel x in image 1>, "y": <int pixel y in image 1>, "confidence": <0..1>, "match": <true|false>}. Use match=false and confidence 0 if the screen does not show that control, or if the screen shows a login page, a checkpoint, a captcha or a restriction notice. Never guess a position.

`<TARGET>` is one of: the Share button under the post, the Share to a group option, the search field in the share
dialog, the first group result, the selected group chip, the Next button, the caption text box, the Post button,
the share result.

Rules applied to the reply: it must parse as that exact object (five fields, 0 <= confidence <= 1, match boolean).
Confidence under 0.7 gets one retake, then the group stops. `match: false` stops the group. A call over 40 s is
treated as a failure.

## 2. Read the first group row (the target check, two separate calls)
Same two images; the crop is the calibrated box of the first group row and `<TARGET>` is
`Read the group name in the FIRST row of the group list, the row this program is about to click. Put only that name,
exactly as written. Do not read the search field.` The reply's `element` text is compared with the planned group name
twice, from two separate screenshots (`guards.row_guard`), and the row is clicked only when both reads match. The
search box text is never used as evidence. An unreadable row stops the group as `target_unreadable`, a different row
as `target_mismatch`, and neither clicks anything.

## 2b. Read the selected group chip (extra check, only where a chip was calibrated)
Same prompt and the same two-call comparison, with `<TARGET>` = `the selected group chip` (`guards.chip_guard`). This
runs only when the calibration recorded a chip, which this UI does not have; it is never the only target check.

## 3. Model access check (read-only, no image, before every run)
> Answer with the single word OK and nothing else.

## 4. Login page check (read-only, one image)
> Is this a Facebook login or sign-in page, or a logged-in Facebook page? Answer in three words.

## 5. Post kind (read-only evidence, recorded only)
> Is this a reel/video post or a normal photo post? Answer: reel, video or normal.

The answer is written to the run log as `post_kind`. It never changes a click: which kind My Bag publishes is a
decision for Ahmed and Rio, not something the program guesses.

## 6. Screen table
The same prompt as (1), once per case, with the case's target. A case passes only when the expected answer comes
back and the point lands inside the expected box; refusal cases pass only when the reply refuses.
