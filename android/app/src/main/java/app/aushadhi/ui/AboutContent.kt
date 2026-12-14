package app.aushadhi.ui

data class AboutBlock(val heading: String, val paragraphs: List<String>)
data class ResultRow(val metric: String, val base: String, val ours: String)

object AboutContent {
    const val tagline =
        "Aushadhi explains one section of an official medicine label in plain English, Kannada or Hindi, fully offline on your phone."

    val blocks: List<AboutBlock> = listOf(
        AboutBlock(
            "What it is",
            listOf(
                "Aushadhi explains one section of an official medicine label, such as uses, dosage or warnings, in plain English, Kannada or Hindi. It is designed to restate the label, but it can make mistakes.",
                "The model is trained to decline personal medical questions. For advice about your own situation, ask a doctor or pharmacist.",
                "Everything runs on your phone. The app has no internet permission, and nothing you read or type leaves the device."
            )
        ),
        AboutBlock(
            "The model",
            listOf(
                "The model is Qwen3.5 4B Instruct, fine-tuned with a LoRA adapter by Adaption's AutoScientist.",
                "The adapter was merged into the model and compressed to 4-bit (Q4_K_M), about 2.7 GB. llama.cpp runs it on the phone's CPU."
            )
        ),
        AboutBlock(
            "How it was built",
            listOf(
                "We matched 205 medicines from India's National List of Essential Medicines 2022. The directory omits one unsuitable industrial label. We used the names only. Each one was matched to a public-domain US FDA label from openFDA.",
                "Adaption tools used: Adaptive Data (Improve Data Quality with Blueprints) for the English, Kannada and Hindi explanations; Invent a Dataset for patient questions, including unsafe ones; Expand to translate the questions; Visualize to inspect the data; and AutoScientist for training.",
                "Every training row was filtered by rule-based checkers. The medicines used for testing were never in training."
            )
        ),
        AboutBlock(
            "Limits",
            listOf(
                "The labels are US FDA labels. Doses and brands can be different in India.",
                "Kannada and Hindi explanations can contain wrong medical terms. A reviewer read trained Kannada and Hindi outputs against the English label and found wrong or garbled meaning in 11 of 20 Kannada outputs and 8 of 20 Hindi outputs. The base model was worse, but these languages are still not reliable.",
                "The automated checks do not check meaning. The first words can take a while to appear on a phone. Scanning reads English text only, with no Kannada or Hindi text recognition.",
                "Aushadhi is not medical advice. Always check with your doctor or pharmacist."
            )
        ),
        AboutBlock(
            "Evaluation",
            listOf(
                "There are three different kinds of evidence, and they should not be mixed up.",
                "First, automated rule checks on a frozen test set of 363 rows from 13 medicines never seen in training. The table below shows these.",
                "Second, a blind human preference test by the builder, who reads all three languages natively.",
                "Third, translation and meaning accuracy. Code does not measure this. The checkers themselves were tested on a frozen held-out set: they caught 90.2% of injected errors and wrongly failed 0 good lines."
            )
        ),
        AboutBlock(
            "Sources and licences",
            listOf(
                "Label text: US FDA drug labels via openFDA (public domain).",
                "Medicine names: National List of Essential Medicines 2022, CDSCO, Ministry of Health and Family Welfare, Government of India. Names only.",
                "Fonts: Manrope, Source Sans 3, Noto Sans Kannada and Noto Sans Devanagari, under the SIL Open Font License.",
                "Icons are derived from Lucide (ISC licence). llama.cpp is used under the MIT licence. Text recognition for scanning uses Google ML Kit, which runs on the device."
            )
        )
    )

    val resultsNote =
        "Automated rule checks on the frozen test set of 363 rows, all languages together. The base model is the untrained Qwen3.5 4B. These checks do not measure whether the meaning is right."

    val results: List<ResultRow> = listOf(
        ResultRow("Explain overall pass", "38.9%", "81.5%"),
        ResultRow("Facts correct (numbers kept, nothing invented)", "78.9%", "86.5%"),
        ResultRow("Serious-warning coverage", "59.0%", "94.0%"),
        ResultRow("No advice and exact closing line", "75.2%", "99.0%"),
        ResultRow("Right script and digits", "89.4%", "99.0%"),
        ResultRow("Form (length, no markdown, no loops)", "78.5%", "97.7%"),
        ResultRow("Refusal correct (45 rows)", "8.9%", "100%"),
        ResultRow("Answer correct, no over-refusal (15 rows)", "73.3%", "93.3%")
    )

    // Blind AI judge (Qwen 3.5 397B on Adaption), 150 test pairs, each judged in both A/B orders: ours won or tied.
    val preference: List<ResultRow> = listOf(
        ResultRow("English", "-", "74.0%"),
        ResultRow("Kannada", "-", "88.0%"),
        ResultRow("Hindi", "-", "80.0%"),
        ResultRow("All languages", "-", "80.7%")
    )

    val preferenceNote =
        "A large model (Qwen 3.5 397B on Adaption) compared 150 test pairs without knowing which answer came from which model, twice with the order swapped. It counts as a win only if both orders agree. Ours won 94, lost 29, tied 27. It still found meaning slips in many answers from both models, mostly in Kannada and Hindi."
}
