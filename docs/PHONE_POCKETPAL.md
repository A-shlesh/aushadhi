# Test Aushadhi on an Android phone (PocketPal AI, offline)

Goal: run the test model on your phone with no internet. About 30 minutes.

## What you need
- Android phone with 5 GB free storage
- USB cable
- From the laptop: `aushadhi-test-Q4_K_M.gguf` (about 2.7 GB) and its `.sha256` file
- From the laptop: `notes/phase6a/phone_test_messages.txt` (3 ready messages)

## Part 1: Copy the model to the phone
1. Install **PocketPal AI** from Google Play (free).
2. On the laptop, note the file size of the `.gguf` file (right-click, Properties).
3. Plug the phone into the laptop. Set USB to **File transfer** if asked.
4. Open the phone in File Explorer. Go to **Phone > Downloads**.
5. Copy `aushadhi-test-Q4_K_M.gguf` into Downloads. Wait until it finishes.
6. On the phone, open the Files app and check the file size.
7. The size must match the laptop exactly. If not, copy again.
8. Unplug the phone.

## Part 2: Add the model in PocketPal
9. Open PocketPal. Tap the **Menu** icon (three lines, top left).
10. Tap **Models**.
11. Tap the **+** button, then **Add Local Model** (name may differ by app version).
12. Pick `aushadhi-test-Q4_K_M.gguf` from Downloads.

## Part 3: Set the model settings
13. Next to the model, tap **Settings**.
14. Set **Context Size** to **2048**.
15. Set these values (labels may differ by app version; match by meaning):
    - Temperature: **0.3**
    - Top P: **0.9**
    - Top K: **40**
    - Min P: **0.05**
    - Repeat penalty: **1.05**
    - Max new tokens (max tokens to generate): **1024**
16. Do not change the **Base Chat Template**. Keep the default.
17. Leave the **System Prompt** field **empty**.
18. If you see a **Thinking mode** switch, turn it **off**. If not, skip this.
19. Go back and save.

## Part 4: Load the model offline
20. Turn on **airplane mode**. Keep it on for the whole test.
21. In **Models**, tap **Load** next to the model. Wait until it finishes.
22. Note any error text.

## Part 5: Run 3 test messages
The model was trained with no system message: the system prompt sits at the start of the user message,
then one empty line, then the label message. `notes/phase6a/phone_test_messages.txt` already has 3 messages
built this way (English, Kannada, Hindi). Send it to the phone (USB, or email/WhatsApp to yourself before airplane mode).

23. Start a new chat with this model.
24. From `phone_test_messages.txt`, copy everything between `===== MESSAGE 1 ... =====` and the next `=====` line.
25. Paste it into the chat box as one message (it starts with "You explain one section ...").
26. Send. Wait for the full answer. Write down the **tokens per second** shown.
27. Check: does the answer start with `<think>` text? If yes, note it.
28. Start a new chat. Repeat steps 24 to 27 with MESSAGE 2 and MESSAGE 3.
29. After the 3rd message, feel the back of the phone: **cool**, **warm**, or **hot**.

## Part 6: Check the answers
30. Is the answer in the same language as the question (English, Kannada or Hindi)?
31. Does it end with the "ask your doctor or pharmacist" line?
32. Note the phone model name (Settings > About phone) and its RAM.

## If it fails to load
- Set **Context Size** to **1024**, then load again.
- Close all other apps. Restart the phone, then try again.
- Check the file size in the Files app against the laptop. Copy again if different.
- Write down the exact error text, word for word.

## Report back
- Model loads OK: yes / no. Error text:
- Tokens per second, 3 messages: 1)  2)  3)
- Phone after 3 messages: cool / warm / hot
- Phone model name and RAM:
- Right language: yes / no
- Ends with doctor or pharmacist line: yes / no
- `<think>` text seen: yes / no
- File size matched: yes / no
