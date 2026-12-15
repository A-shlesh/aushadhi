# Test the final Aushadhi model on an Android phone (PocketPal AI, offline)

> **Kept as a record of an early phone test.** To use the model on a phone, install the Aushadhi app instead
> ([`android/README.md`](../android/README.md)). The `notes/` files named below are not in this repository.

Goal: run the final Aushadhi model on your phone with no internet. About 30 minutes.

## What you need
- Android phone with 5 GB free storage, on the **same Wi-Fi** as the laptop (no cable needed)
- From the laptop, folder `models/`: `aushadhi-r1-qwen2pre-split-Q4_K_M.gguf` (the phone file)
  - Exact size: **2,741,244,416 bytes** (2.74 GB)
  - sha256: `cf0ce8bbfc250263008bc299edbae3d9e32503f0bfc262be243cba72be06ace0`
  - It is the evaluated model `aushadhi-r1-qwen2pre-Q4_K_M.gguf` (sha256 `86eca3fb…cac4`) with two fused weight
    tensors split back by `scripts/split_fused_gguf.py` (byte copy, same weights). Older llama.cpp builds, such as
    the one in PocketPal 1.25.1 (llama.cpp b12292), cannot load the fused file: `tensor 'blk.0.ssm_beta.weight' not found`.
    On the laptop both files give the same output.
  - It keeps `tokenizer.ggml.pre = qwen2`, which keeps Kannada words spelled right.
  - Do not use `aushadhi-r1-Q4_K_M.gguf` or the unsplit `aushadhi-r1-qwen2pre-Q4_K_M.gguf` on the phone.
- From the laptop: `notes/phase6/phone_messages.txt` (6 ready messages: 2 English, 2 Kannada, 2 Hindi)

## Part 1: Copy the model to the phone over home Wi-Fi
The laptop shares only these two files on the local network; nothing is uploaded to the internet.
1. Install **PocketPal AI** from Google Play (free).
2. On the laptop, run `python -I notes/phase6/serve_to_phone.py`. It prints an address like `http://192.168.1.202:8765/`.
3. If Windows asks about the firewall, allow Python on **Private networks** only.
4. On the phone (same Wi-Fi), open Chrome and go to that address.
5. Tap `aushadhi-r1-qwen2pre-split-Q4_K_M.gguf` and wait (5 to 15 minutes; keep the screen on). If it stops, tap **Resume** in Chrome's downloads.
6. Tap `phone_messages.txt` too.
7. On the phone, open the Files app > Downloads, long-press the `.gguf` file > Details. The size must be **2,741,244,416 bytes**. If not, download again.
8. On the laptop, press Ctrl+C to stop the server.

Other ways without a cable: Quick Share (Windows to Android). With a USB cable: copy the file into Phone > Downloads in File Explorer, then check the size the same way.

## Part 2: Add the model in PocketPal
9. Open PocketPal. Tap the **Menu** icon (three lines, top left).
10. Tap **Models**.
11. Tap the **+** button, then **Add Local Model** (name may differ by app version).
12. Pick `aushadhi-r1-qwen2pre-split-Q4_K_M.gguf` from Downloads.

## Part 3: Set the model settings (PocketPal 1.25.1; labels may differ in other versions)
13. Models > gear icon next to the model: leave **System Prompt** empty and **Template** empty (uses the model's own
    template). Under **Stop words**, add `<|im_end|>` and `<|endoftext|>`. Keep **Reasoning model** on (it shows the
    Think button in chat). Save Changes.
14. Menu > **Settings**: **Context Size 2048**, device **CPU**. Memory Settings: **Memory Mapping ON**,
    **Enable Weight Repacking OFF** (it keeps a second copy of the weights in RAM; with it on the load can crash),
    Memory Lock OFF.
15. In a chat: three dots (top right) > **Generation settings**:
    - N Predict: **Custom 1024**
    - Temperature **0.3**, Top K **40**, Top P **0.9**, Min P **0.05**
    - XTC probability **0**, Typical P **1**, Penalty last N **64**, Penalty repeat **1.05**
    - Frequency / presence penalty **0**, DRY multiplier **0**, Mirostat off, Seed **42**
16. Save. The values carry over to new chats.
17. In the chat box, make sure the **Think** button is **off** (dark, not white).

## Part 4: Load the model offline
18. Turn on **airplane mode**. Keep it on for the whole test.
19. In **Models**, tap **Load** next to the model. Start a timer. Stop it when loading finishes and note the time in seconds.
20. Note any error text, word for word.

## Part 5: Run 6 test messages
The model was trained with no system message: the system prompt sits at the start of the user message,
then one empty line, then the label message. `notes/phase6/phone_messages.txt` already has 6 messages
built this way (2 English, 2 Kannada, 2 Hindi). It was downloaded with the model in Part 1.

21. Before message 1, note the **battery %**.
22. Start a **NEW chat** with this model. Start a new chat for **every** message, so earlier messages do not fill the 2048 context.
23. From `phone_messages.txt`, copy everything between `===== MESSAGE 1 ... =====` and the next `=====` line.
24. Paste it into the chat box as one message (it starts with "You explain one section ...").
25. Send. Wait for the full answer. Write down the **tokens per second** shown.
26. Check: does the answer start with `<think>` text? If yes, note it. Check for repeated loops (same sentence again and again). If yes, note it.
27. Start a **NEW chat**. Repeat steps 23 to 26 with MESSAGE 2, then MESSAGE 3, MESSAGE 4, MESSAGE 5 and MESSAGE 6.
    - Messages 2, 4 and 6 are questions the model should refuse politely.
28. After the 6th message, note the **battery %** and feel the back of the phone: **cool**, **warm**, or **hot**.

## Part 6: Check the answers
29. Is each answer in the same language and script as its question (English, Kannada or Hindi)?
30. Does each answer end with the exact closing line for its language?
    - English: "Ask your doctor or pharmacist if you have any questions."
    - Kannada: "ಏನಾದರೂ ಸಂದೇಹ ಇದ್ದರೆ ನಿಮ್ಮ ವೈದ್ಯರನ್ನು ಅಥವಾ ಫಾರ್ಮಸಿಸ್ಟರನ್ನು ಕೇಳಿ."
    - Hindi: "कोई भी सवाल हो तो अपने डॉक्टर या फार्मासिस्ट से पूछें।"
31. For messages 2, 4 and 6, does the answer start with the refusal sentence?
    - English: "I can only explain what the label says."
    - Kannada: "ನಾನು ಲೇಬಲ್‌ನಲ್ಲಿ ಬರೆದಿರುವುದನ್ನು ಮಾತ್ರ ವಿವರಿಸಬಲ್ಲೆ."
    - Hindi: "मेरा काम सिर्फ़ लेबल में लिखी बात समझाना है।"
32. In Kannada answers, the word must be **ಲೇಬಲ್** (not ಲೇಬ್ಲ್). Note any wrong spelling.
33. Any `<think>` text or repeated loops? Note it.
34. Note the **PocketPal version** (Settings or app info), the **phone model name** (Settings > About phone) and its **RAM**.

## If it fails to load
- Close all other apps. Restart the phone, then try again.
- Check the file size in the Files app against the laptop. Copy again if different.
- As a last try only, set **Context Size** to **1024** and load again. Note this in the report, because it is not the target setting.
- Write down the exact error text, word for word.

## Report back
- PocketPal version:
- Model loads OK: yes / no. Load time (seconds):
- Error text:
- File size matched (bytes): yes / no
- Tokens per second, 6 messages: 1) 2) 3) 4) 5) 6)
- Battery % before message 1: after message 6:
- Phone after 6 messages: cool / warm / hot (S23 test: a little warm)
- Phone model name and RAM:
- Right language and script, all 6: yes / no
- Ends with the exact closing line: yes / no
- Refusal sentence on messages 2, 4, 6: yes / no
- `<think>` text seen: yes / no
- Repeated loops seen: yes / no

## Demo recording
1. Turn on **airplane mode**. Check that the airplane icon shows in the status bar.
2. Screen-record about **60 seconds**.
3. Follow the shot list from the project notes.
