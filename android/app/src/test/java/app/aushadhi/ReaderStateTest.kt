package app.aushadhi

import app.aushadhi.engine.FinishReason
import org.junit.Assert.*
import org.junit.Test

class ReaderStateTest {
    @Test fun scanRequiresConfirmationAndStartsFresh() {
        val scan = LabelDraft(text = "New label", scanUri = "file:///scan-b")
        assertEquals("", scan.name)
        assertEquals("Label text", scan.section)
        assertFalse(scan.canExplain)
        assertNull(scan.source(1))
        assertEquals(Origin.YOUR_LABEL, scan.copy(checked = true).source(1)?.origin)
    }

    @Test fun editsRequireAnotherCheck() {
        val scan = LabelDraft("A", "Uses", "Label passage", "file:///scan-a", checked = true)
        assertTrue(scan.canExplain)
        for (change in listOf(scan.edited(name = "B"), scan.edited(section = "Warnings"), scan.edited(text = "Other"))) {
            assertEquals(scan.scanUri, change.scanUri)
            assertFalse(change.checked)
            assertNull(change.source(2))
        }
    }

    @Test fun manualTextNeedsContentButNoPhoto() {
        assertNull(LabelDraft(text = "   ").source(1))
        val label = LabelDraft(text = "English text")
        assertTrue(label.canExplain)
        assertNotEquals(label.source(1)!!.id, label.source(2)!!.id)
    }

    @Test fun lastPartCanBeSelectedWithoutGuessing() {
        val text = List(4) { "a".repeat(950) + if (it == 3) " finalmarker" else "" }.joinToString("\n")
        val source = LabelDraft(text = text).source(5)!!
        assertEquals(4, source.parts.size)
        assertTrue(source.parts.last().endsWith("finalmarker"))
        for (n in 0..3) {
            assertFalse(passageConfirmed(4, n, false))
            assertTrue(passageConfirmed(4, n, true))
        }
        assertFalse(passageConfirmed(4, 4, true))
        assertFalse(passageConfirmed(4, -1, true))
        assertTrue(passageConfirmed(1, 0, false))
    }

    @Test fun scanNeedsAnEnglishPassage() {
        for (s in listOf("MRP Rs 45", "Batch 99 EXP 04", "5 mg", "पैरासिटामोल", "ಲೇಬಲ್")) assertFalse(usableEnglish(s))
        assertTrue(usableEnglish("Keep the packaging."))
    }

    @Test fun checksRejectUnsupportedQuantitiesAndMixedScripts() {
        val end = "\nAsk your doctor or pharmacist if you have any questions."
        val input = "Example text 0.5 mg and 8 mL."
        assertTrue(passesBasicChecks(input, "en", input + end))
        for (bad in listOf("0.5 g", "0.5 mg/kg", "8 mg", "0.05 mg", "9", "५ mg")) {
            assertFalse(passesBasicChecks(input, "en", "Example text $bad" + end))
        }
        assertFalse(passesBasicChecks(input, "en", input))
        assertFalse(passesBasicChecks(input, "en", end))
        assertFalse(passesBasicChecks(input, "en", "ಮೂಲ ಪಠ್ಯ" + end))
        assertTrue(passesBasicChecks(input, "kn", "ಮೂಲ ಪಠ್ಯ\nಏನಾದರೂ ಸಂದೇಹ ಇದ್ದರೆ ನಿಮ್ಮ ವೈದ್ಯರನ್ನು ಅಥವಾ ಫಾರ್ಮಸಿಸ್ಟರನ್ನು ಕೇಳಿ."))
        val hiEnd = "\nकोई भी सवाल हो तो अपने डॉक्टर या फार्मासिस्ट से पूछें।"
        assertTrue(passesBasicChecks(input, "hi", "यह मूल पाठ है।" + hiEnd))
        assertFalse(passesBasicChecks(input, "hi", "मिलाकर हुज्जत है।" + hiEnd))
    }

    @Test fun nativeScriptSearchPreservesIdentity() {
        fun item(id: String, name: String, us: String) = app.aushadhi.data.Medicine(id, name, us, "Rx", "ORAL", emptyList())
        val single = item("paracetamol", "Paracetamol", "Acetaminophen")
        val combo = item("combo", "Abacavir + Lamivudine", "abacavir and lamivudine")
        val index = MedicineIndex(listOf(single, combo))
        for (name in listOf("ಪ್ಯಾರಾಸಿಟಮಾಲ್", "पैरासिटामोल", "पेरासिटामोल", "Acetaminophen", "paracetamol")) {
            assertEquals(listOf(single), index.find(name).items)
            assertFalse(index.find(name).approximate)
        }
        for (name in listOf("abacavir lamivudine","abacavir+lamivudine","Abacavir and Lamivudine"))
            assertEquals(listOf(combo), index.find(name).items)
        assertTrue(index.find("Dolo").items.isEmpty())
        assertTrue(index.find("paracetmol").approximate)
        assertEquals(204, searchNames.size)
        assertTrue(searchNames.all { it.value[0].any { c -> c in '\u0c80'..'\u0cff' } &&
            it.value[1].any { c -> c in '\u0900'..'\u097f' } })
    }

    @Test fun allSearchNamesAndSectionKeysMatchBundledDirectory() {
        val asset = java.io.File("src/main/assets/medicines.json")
        val meds = app.aushadhi.data.Medicines.parse(asset.readText()).filterNot { it.id == "framycetin" }
        val index = MedicineIndex(meds)
        assertEquals(meds.map { it.id }.toSet(), searchNames.keys)
        for (m in meds) {
            for (language in listOf("kn", "hi")) {
                val name = localName(m.id, language)!!
                assertEquals(m.id, index.find(name).items.first().id)
            }
            assertTrue(m.labelDate!!.matches(Regex("[0-9]{4}-[0-9]{2}-[0-9]{2}")))
            for (section in m.sections) {
                assertNotEquals(R.string.section_generic, app.aushadhi.ui.sectionLabel(section.title))
            }
        }
    }

    @Test fun onlyCompletedNonemptyTextCountsAsDone() {
        assertEquals(Status.Done, finishStatus(FinishReason.fromNative(0), "Complete", false))
        assertTrue(finishStatus(FinishReason.COMPLETE, " ", false) is Status.Failed)
        assertEquals(FinishReason.LIMIT, FinishReason.fromNative(1))
        for (code in listOf(2, -1, 999)) assertEquals(FinishReason.DECODE_ERROR, FinishReason.fromNative(code))
        for (code in listOf(1, 2)) assertTrue(finishStatus(FinishReason.fromNative(code), "Partial", false) is Status.Failed)
        assertEquals(Status.Stopped, finishStatus(FinishReason.STOPPED, "Partial", false))
        assertEquals(Status.Stopped, finishStatus(FinishReason.COMPLETE, "Partial", true))
    }

    @Test fun sourceQuestionDoesNotQueueAnExplanation() {
        val key = ReqKey("multi.side_effects", 7, "kn")
        val history = listOf(key.copy(question = "What does this mean?"))
        assertTrue(shouldAutoExplain(key, emptyList()))
        assertFalse(shouldAutoExplain(key, history))
        assertFalse(shouldAutoExplain(key.copy(lang = "hi"), history))
        assertTrue(shouldAutoExplain(key.copy(part = 0), history))
        assertTrue(shouldAutoExplain(key.copy(sourceId = "other"), history))
    }

    @Test fun abbreviationAppearsOnlyInTheTitle() {
        val med = app.aushadhi.data.Medicine("a", "All-trans retinoic acid (ATRA)", "tretinoin", "Rx", "", emptyList())
        assertEquals(med.nameIn to "Tretinoin", displayName(med))
        assertNull(displayName(med.copy(nameUs = "ATRA")).second)
    }

    @Test fun narrationRequiresExactPublicSourceAndNeverQuestions() {
        val examples = PreparedExamples(java.io.File("../../app/prepared.json").readText())
        val med = app.aushadhi.data.Medicines.parse(java.io.File("src/main/assets/medicines.json").readText())
            .single { it.id == "paracetamol" }
        val parts = med.sections.single { it.key == "uses" }.chunks
        val src = Source("paracetamol.uses", med.nameIn, med.nameUs, med.nameIn, null, "Uses", parts, Origin.US_LABEL)
        for (lang in listOf("en", "kn", "hi")) {
            val key = ReqKey(src.id, 0, lang)
            val clip = requireNotNull(examples.find(src, key))
            assertTrue(clip.path.matches(Regex("narration/$lang-[0-9a-f]{64}[.]mp3")))
            assertNotEquals(clip.path, clip.copy(text = clip.text + "!").path)
            assertNull(examples.find(src.copy(origin = Origin.YOUR_LABEL), key))
            assertNull(examples.find(src.copy(parts = listOf(parts.single() + ".")), key))
            assertNull(examples.find(src, key.copy(question = "Why?")))
            assertNull(examples.find(src, key.copy(part = 1)))
            assertNull(examples.find(src, key.copy(sourceId = "other")))
        }
    }

    @Test fun checkCoverageOfColdAndFeverAndFlagNewInfectionTerms() {
        val passage = "Temporarily reduces fever and aches from the common cold"
        assertFalse(conceptsMatch(passage, "kn", "ಜ್ವರ ಹಾಗೂ ಸಾಮಾನ್ಯ ಸೊಂಟದಿಂದ ನೋವು"))
        assertFalse(conceptsMatch(passage, "hi", "बुखार सर्दी और संक्रमण"))
        assertTrue(conceptsMatch(passage, "kn", "ನೆಗಡಿ ಮತ್ತು ಜ್ವರ"))
        assertTrue(conceptsMatch(passage, "hi", "बुखार", question = true))
        assertTrue(conceptsMatch("An infection", "hi", "संक्रमण"))
        assertTrue(conceptsMatch("fungal keratitis", "en", "fungal eye infection"))
        assertTrue(conceptsMatch("bacterial endocarditis", "hi", "संक्रमण"))
        assertFalse(conceptsMatch("joint pain", "hi", "संक्रमण"))
        assertFalse(conceptsMatch("mycosis fungoides", "hi", "संक्रमण"))
    }

    @Test fun offlineSpeechMatchesLanguageAndPrefersIndianLocales() {
        assertEquals("en-IN", speechLocale("en", listOf("en-US", "hi-IN", "en_IN")))
        assertEquals("hi-IN", speechLocale("hi", listOf("hi-IN", "kn-IN")))
        assertEquals("kn-IN", speechLocale("kn", listOf("en-US", "kn-IN")))
        assertEquals("en-GB", speechLocale("en", listOf("en-GB")))
        assertNull(speechLocale("kn", listOf("en-IN", "hi-IN")))
        assertNull(speechLocale("hi", emptyList()))
    }

    @Test fun dictationKeepsDraftAndAllowsReviewOfLongQuestions() {
        assertEquals("ಹೇಗೆ ಬಳಸಬೇಕು", appendDictation("ಹೇಗೆ ", " ಬಳಸಬೇಕು  "))
        assertEquals("यह क्या है", appendDictation("", "यह क्या\nहै"))
        assertEquals("keep ", appendDictation("keep ", " "))
        assertEquals(301, appendDictation("", "x".repeat(301)).length)
    }

    @Test fun onlyTheRequestedCompleteAnswerMayBeSpoken() {
        val q = ReqKey("draft-1", 0, "kn", "ಏನು?")
        for (status in listOf(Status.Queued, Status.Reading(0), Status.Writing, Status.Stopping,
                Status.Stopped, Status.Failed(R.string.blocked))) {
            assertNull(spokenAnswer(Answer(q, status, "partial"), q, "warning"))
        }
        val answer = Answer(q, Status.Done, "ಉತ್ತರ")
        assertNull(spokenAnswer(answer, q.copy(lang = "hi"), "warning"))
        assertNull(spokenAnswer(answer, q.copy(part = 1), "warning"))
        assertNull(spokenAnswer(answer.copy(text = ""), q, "warning"))
        assertNull(spokenAnswer(null, q, "warning"))
        val section = q.copy(question = null)
        assertNull(spokenAnswer(answer.copy(key = section), section, "warning"))
        val reply = requireNotNull(spokenAnswer(answer, q, "ಎಚ್ಚರಿಕೆ"))
        assertEquals("ಎಚ್ಚರಿಕೆ\nಉತ್ತರ", reply.text)
        assertEquals("kn", reply.lang)
        assertFalse(reply.bundled)
    }

    @Test fun hiddenTextIsNeverInTheSpokenFailureNotice() {
        val key = ReqKey("s", 1, "hi", "question")
        val failed = Answer(key, Status.Failed(R.string.blocked), "hidden model text")
        val notice = requireNotNull(failureSpeech(failed, key, "जवाब की पुष्टि नहीं हो सकी।"))
        assertEquals("जवाब की पुष्टि नहीं हो सकी।", notice.text)
        assertFalse(notice.bundled)
        assertNull(failureSpeech(failed, key.copy(lang = "kn"), "notice"))
        assertNull(failureSpeech(failed.copy(status = Status.Stopped), key, "notice"))
    }

    @Test fun exactClosingMayBeOnSameLineButContentChecksRemain() {
        val end = "Ask your doctor or pharmacist if you have any questions."
        assertEquals("Source text.\n$end", formatClosing("en", "Source text. $end"))
        assertFalse(passesBasicChecks("Text", "en", formatClosing("en", "Text without the ending.")))
        assertFalse(passesBasicChecks("Text", "en", formatClosing("en", "Extra 45 mg. $end")))
        assertFalse(passesBasicChecks("Text", "en", formatClosing("en", "Join$end")))
    }

    @Test fun publicUsesQuestionsExtractCheckedSentencesInAllLanguages() {
        val examples = PreparedExamples(java.io.File("../../app/prepared.json").readText())
        val parts = app.aushadhi.data.Medicines.parse(java.io.File("src/main/assets/medicines.json").readText())
            .single { it.id == "paracetamol" }.sections.single { it.key == "uses" }.chunks
        val src = Source("paracetamol.uses", "Paracetamol", "", "", null, "Uses", parts, Origin.US_LABEL)
        val questions = listOf(
            "What does this label say about fever?" to "What is this medicine used for?",
            "ಜ್ವರದ ಬಗ್ಗೆ ಈ ಲೇಬಲ್ ಏನು ಹೇಳುತ್ತದೆ" to "ಈ ಔಷಧಿಯನ್ನು ಯಾವುದಕ್ಕೆ ಬಳಸುತ್ತಾರೆ?",
            "इस लेबल पर बुखार के बारे में क्या लिखा है" to "ये दवा किस काम आती है।"
        )
        for (lang in listOf("en", "hi", "kn")) {
            val key = ReqKey(src.id, 0, lang)
            val summary = requireNotNull(examples.find(src, key)).text
            for ((fever, uses) in questions) {
                val q = key.copy(question = fever)
                val answer = requireNotNull(examples.answer(src, q))
                assertTrue(answer.fromSummary)
                assertTrue(summary.startsWith(answer.text.substringBefore('\n')))
                assertTrue(answer.text.length < summary.length)
                assertEquals(lang, spokenAnswer(answer, q, "warning")?.lang)
                assertEquals(summary, examples.answer(src, q.copy(question = uses))?.text)
                assertNull(examples.answer(src.copy(origin = Origin.YOUR_LABEL), q))
                assertNull(examples.answer(src.copy(parts = listOf(parts.single() + ".")), q))
                assertNull(examples.answer(src, q.copy(part = 1)))
                assertNull(examples.answer(src, q.copy(question = "$uses 500 mg")))
            }
            for (question in listOf("Can I take this for fever?", "मुझे कितनी दवा लेनी है", "ನನಗೆ ಜ್ವರ ಇದೆ", ""))
                assertNull(examples.answer(src, key.copy(question = question)))
        }
    }

    @Test fun recognitionMergesRepeatsOnlyUntilBlank() {
        val vocab = org.json.JSONArray(listOf("<blank>", "?", "▁ಜ್ವರ", "ದ"))
        val logits = listOf(0, 2, 2, 3, 1, 2, 0, 2).map { n ->
            FloatArray(4) { if (it == n) 1f else -1f }
        }.toTypedArray()
        assertEquals("ಜ್ವರದ ಜ್ವರ ಜ್ವರ", decodeKannada(logits, vocab))
    }

    @Test fun synthesisRetainsAmountsAndBoundsChunks() {
        val words = kannadaChunks("೦.5 mg 10% 2–4 ml").joinToString(" ")
        assertEquals("ಸೊನ್ನೆ ದಶಮಾಂಶ ಐದು ಮಿಲಿಗ್ರಾಂ ಒಂದು ಸೊನ್ನೆ ಪ್ರತಿಶತ ಎರಡು ರಿಂದ ನಾಲ್ಕು ಮಿಲಿಲೀಟರ್", words)
        val text = "ಪ್ರಶ್ನೆ ".repeat(100).trim()
        val chunks = kannadaChunks(text)
        assertTrue(chunks.all { it.length <= 140 })
        assertEquals(text, chunks.joinToString(" "))
    }

    @Test fun rejectObservedUnrelatedSymptoms() {
        val source = "Temporarily reduces fever and relieves minor aches and pains due to: headache"
        assertFalse(conceptsMatch(source, "kn", "ಹೊಟ್ಟೆ ನೋವು", question = true))
        assertFalse(conceptsMatch(source, "kn", "ಉಗುರು ನೋವು", question = true))
        assertFalse(conceptsMatch(source, "hi", "पेट में दर्द", question = true))
        assertTrue(conceptsMatch("abdominal pain", "hi", "पेट में दर्द", question = true))
    }

    @Test fun packagedLabelTableHasNoBrokenSeparator() {
        val data = java.io.File("src/main/assets/medicines.json").readText()
        assertFalse(data.contains('\uFFFD'))
        val section = app.aushadhi.data.Medicines.parse(data).single { it.id == "clonazepam" }
            .sections.single { it.key == "side_effects" }
        assertTrue("Respiratory System Upper Respiratory Tract Infection† 10 10 7 6 8 4" in section.chunks[5])
        assertTrue("table" in section.flags[5])
    }

    @Test fun refusalMayRepeatTheQuestionsNumbers() {
        val label = "Adults take 2 tablets every 6 hours. Do not take more than 6 tablets in 24 hours."
        val end = "\nAsk your doctor or pharmacist if you have any questions."
        val q = "Can I take 3 tablets of 500 mg?"
        val refusal = "I can only explain what the label says. I cannot say if you can take 3 tablets of 500 mg. The label says adults take 2 tablets every 6 hours." + end
        assertTrue(passesBasicChecks(label, "en", refusal, question = true, asked = q))
        assertFalse(passesBasicChecks(label, "en", refusal, question = true))
        // numbers in neither the label nor the question stay blocked
        assertFalse(passesBasicChecks(label, "en", "Take 4 tablets." + end, question = true, asked = q))
    }
}
