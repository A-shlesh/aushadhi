package app.aushadhi

import app.aushadhi.data.Medicine
import java.text.Normalizer

// Search spellings only. Identity, source and model prompt always use the directory record.
internal val searchNames = mapOf(
    "abacavir" to listOf("ಅಬಾಕಾವಿರ್", "अबाकाविर", "ಅಬಕಾವಿರ್", "एबाकाविर"),
    "abacavir_lamivudine" to listOf("ಅಬಾಕಾವಿರ್ + ಲ್ಯಾಮಿವುಡಿನ್", "अबाकाविर + लैमिवुडिन"),
    "acetazolamide" to listOf("ಅಸೆಟಾಜೋಲಮೈಡ್", "एसीटाज़ोलामाइड"),
    "acyclovir" to listOf("ಅಸೈಕ್ಲೋವಿರ್", "एसाइक्लोविर"),
    "albendazole" to listOf("ಅಲ್ಬೆಂಡಜೋಲ್", "एल्बेंडाज़ोल"),
    "all_trans_retinoic_acid" to listOf("ಆಲ್ ಟ್ರಾನ್ಸ್ ರೆಟಿನೋಯಿಕ್ ಆಮ್ಲ", "ऑल ट्रांस रेटिनोइक एसिड"),
    "allopurinol" to listOf("ಅಲೋಪ್ಯುರಿನಾಲ್", "एलोप्यूरिनॉल"),
    "amiodarone" to listOf("ಅಮಿಯೊಡರೋನ್", "एमियोडारोन"),
    "amitriptyline" to listOf("ಅಮಿಟ್ರಿಪ್ಟಿಲಿನ್", "एमिट्रिप्टिलीन"),
    "amlodipine" to listOf("ಅಮ್ಲೋಡಿಪಿನ್", "एम्लोडिपिन", "ಆಮ್ಲೋಡಿಪಿನ್"),
    "amoxicillin" to listOf("ಅಮೋಕ್ಸಿಸಿಲಿನ್", "अमोक्सिसिलिन", "एमोक्सिसिलिन"),
    "amoxicillin_clavulanic_acid" to listOf("ಅಮೋಕ್ಸಿಸಿಲಿನ್ + ಕ್ಲಾವುಲಾನಿಕ್ ಆಮ್ಲ", "अमोक्सिसिलिन + क्लैवुलैनिक एसिड"),
    "artemether_lumefantrine" to listOf("ಆರ್ಟಿಮೆಥರ್ + ಲುಮೆಫ್ಯಾಂಟ್ರಿನ್", "आर्टीमेथर + ल्यूमेफैन्ट्रिन"),
    "aspirin" to listOf("ಆಸ್ಪಿರಿನ್", "एस्पिरिन", "ಆಸ್ಪಿರಿನ್", "ऍस्पिरिन"),
    "atorvastatin" to listOf("ಅಟೋರ್ವಾಸ್ಟಾಟಿನ್", "एटोरवास्टेटिन"),
    "atropine" to listOf("ಅಟ್ರೋಪಿನ್", "एट्रोपिन"),
    "azathioprine" to listOf("ಅಜಾಥಿಯೊಪ್ರಿನ್", "एज़ाथियोप्रिन"),
    "azithromycin" to listOf("ಅಜಿಥ್ರೊಮೈಸಿನ್", "एज़िथ्रोमाइसिन", "ಅಜಿಥ್ರೋಮೈಸಿನ್", "एजिथ्रोमाइसिन"),
    "baclofen" to listOf("ಬ್ಯಾಕ್ಲೋಫೆನ್", "बैक्लोफेन"),
    "bedaquiline" to listOf("ಬೆಡಾಕ್ವಿಲಿನ್", "बेडाक्विलिन"),
    "benzoyl_peroxide" to listOf("ಬೆಂಜಾಯಿಲ್ ಪೆರಾಕ್ಸೈಡ್", "बेंज़ॉयल पेरोक्साइड"),
    "betamethasone_48" to listOf("ಬೀಟಾಮೆಥಾಸೋನ್", "बीटामेथासोन"),
    "bicalutamide" to listOf("ಬಿಕಾಲುಟಮೈಡ್", "बिकालुटामाइड"),
    "bisacodyl" to listOf("ಬಿಸಾಕೋಡಿಲ್", "बिसाकोडिल"),
    "budesonide" to listOf("ಬುಡೆಸೋನೈಡ್", "बुडेसोनाइड"),
    "budesonide_formoterol" to listOf("ಬುಡೆಸೋನೈಡ್ + ಫಾರ್ಮೋಟೆರೋಲ್", "बुडेसोनाइड + फॉर्मोटेरोल"),
    "caffeine" to listOf("ಕೆಫೀನ್", "कैफीन"),
    "calcium_carbonate" to listOf("ಕ್ಯಾಲ್ಸಿಯಂ ಕಾರ್ಬೊನೇಟ್", "कैल्शियम कार्बोनेट"),
    "calcium_folinate" to listOf("ಕ್ಯಾಲ್ಸಿಯಂ ಫೋಲಿನೇಟ್", "कैल्शियम फोलिनेट"),
    "capecitabine" to listOf("ಕ್ಯಾಪೆಸಿಟಾಬಿನ್", "कैपेसिटाबीन"),
    "carbamazepine" to listOf("ಕಾರ್ಬಮಾಜೆಪಿನ್", "कार्बामाज़ेपिन"),
    "carboxymethyl_cellulose" to listOf("ಕಾರ್ಬಾಕ್ಸಿಮಿಥೈಲ್ ಸೆಲ್ಯುಲೋಸ್", "कार्बोक्सीमेथिल सेलुलोज"),
    "cefadroxil" to listOf("ಸೆಫಾಡ್ರಾಕ್ಸಿಲ್", "सेफाड्रोक्सिल"),
    "cefixime" to listOf("ಸೆಫಿಕ್ಸಿಮ್", "सेफिक्सिम"),
    "cefuroxime" to listOf("ಸೆಫ್ಯುರಾಕ್ಸಿಮ್", "सेफ्यूरोक्सिम"),
    "cetirizine" to listOf("ಸೆಟಿರಿಜಿನ್", "सेटिरिज़िन", "ಸೆಟ್ರಿಜಿನ್", "सिट्रीज़ीन"),
    "chlorambucil" to listOf("ಕ್ಲೋರಾಂಬುಸಿಲ್", "क्लोरैम्बुसिल"),
    "chlorhexidine" to listOf("ಕ್ಲೋರ್ಹೆಕ್ಸಿಡಿನ್", "क्लोरहेक्सिडिन"),
    "chloroquine" to listOf("ಕ್ಲೋರೋಕ್ವಿನ್", "क्लोरोक्विन"),
    "ciclosporin" to listOf("ಸೈಕ್ಲೋಸ್ಪೋರಿನ್", "साइक्लोस्पोरिन"),
    "ciprofloxacin" to listOf("ಸಿಪ್ರೋಫ್ಲೋಕ್ಸಾಸಿನ್", "सिप्रोफ्लोक्सासिन"),
    "clarithromycin" to listOf("ಕ್ಲಾರಿಥ್ರೊಮೈಸಿನ್", "क्लैरिथ्रोमाइसिन"),
    "clindamycin" to listOf("ಕ್ಲಿಂಡಾಮೈಸಿನ್", "क्लिंडामाइसिन"),
    "clobazam" to listOf("ಕ್ಲೋಬಜಾಮ್", "क्लोबाज़ाम"),
    "clofazimine" to listOf("ಕ್ಲೋಫಾಜಿಮಿನ್", "क्लोफाज़िमिन"),
    "clomifene" to listOf("ಕ್ಲೋಮಿಫೀನ್", "क्लोमिफीन"),
    "clomipramine" to listOf("ಕ್ಲೋಮಿಪ್ರಮಿನ್", "क्लोमिप्रामिन"),
    "clonazepam" to listOf("ಕ್ಲೋನಾಜೆಪಾಮ್", "क्लोनाज़ेपाम"),
    "clopidogrel" to listOf("ಕ್ಲೋಪಿಡೋಗ್ರೆಲ್", "क्लोपिडोग्रेल"),
    "clotrimazole" to listOf("ಕ್ಲೋಟ್ರಿಮಜೋಲ್", "क्लोट्रिमाज़ोल"),
    "clozapine" to listOf("ಕ್ಲೋಜಾಪಿನ್", "क्लोज़ापिन"),
    "co_trimoxazole" to listOf("ಕೋ ಟ್ರೈಮೋಕ್ಸಜೋಲ್", "को ट्रिमोक्साज़ोल"),
    "colchicine" to listOf("ಕೊಲ್ಚಿಸಿನ್", "कोल्चिसिन"),
    "cyclophosphamide" to listOf("ಸೈಕ್ಲೋಫಾಸ್ಫಮೈಡ್", "साइक्लोफॉस्फामाइड"),
    "cycloserine" to listOf("ಸೈಕ್ಲೋಸೆರಿನ್", "साइक्लोसेरिन"),
    "dabigatran" to listOf("ಡ್ಯಾಬಿಗಾಟ್ರಾನ್", "डैबिगैट्रान"),
    "dapsone" to listOf("ಡ್ಯಾಪ್ಸೋನ್", "डैप्सोन"),
    "darunavir" to listOf("ಡಾರುನಾವಿರ್", "डारुनाविर"),
    "dexamethasone" to listOf("ಡೆಕ್ಸಾಮೆಥಾಸೋನ್", "डेक्सामेथासोन"),
    "diazepam" to listOf("ಡಯಾಜೆಪಾಮ್", "डायज़ेपाम"),
    "diclofenac" to listOf("ಡೈಕ್ಲೋಫೆನಾಕ್", "डाइक्लोफेनाक"),
    "dicyclomine" to listOf("ಡೈಸೈಕ್ಲೊಮಿನ್", "डाइसाइक्लोमिन"),
    "digoxin" to listOf("ಡಿಗಾಕ್ಸಿನ್", "डिगॉक्सिन"),
    "diltiazem" to listOf("ಡಿಲ್ಟಿಯಾಜೆಮ್", "डिल्टियाज़ेम"),
    "dolutegravir" to listOf("ಡೊಲುಟೆಗ್ರಾವಿರ್", "डोलुटेग्राविर"),
    "donepezil" to listOf("ಡೊನೆಪೆಜಿಲ್", "डोनेपेज़िल"),
    "doxycycline" to listOf("ಡಾಕ್ಸಿಸೈಕ್ಲಿನ್", "डॉक्सीसाइक्लिन"),
    "efavirenz" to listOf("ಎಫಾವಿರೆಂಜ್", "एफाविरेंज़"),
    "enalapril" to listOf("ಎನಾಲಾಪ್ರಿಲ್", "एनालाप्रिल"),
    "entecavir" to listOf("ಎಂಟೆಕಾವಿರ್", "एन्टेकाविर"),
    "escitalopram" to listOf("ಎಸ್ಸಿಟಾಲೋಪ್ರಾಮ್", "एस्सिटालोप्राम"),
    "ethambutol" to listOf("ಎಥಾಂಬುಟಾಲ್", "एथाम्बुटोल"),
    "ethinylestradiol_levonorgestrel" to listOf("ಎಥಿನೈಲ್ ಎಸ್ಟ್ರಾಡಿಯೋಲ್ + ಲೆವೊನಾರ್ಜೆಸ್ಟ್ರೆಲ್", "एथिनिल एस्ट्राडियोल + लेवोनॉरजेस्ट्रेल"),
    "etoposide" to listOf("ಎಟೋಪೋಸೈಡ್", "एटोपोसाइड"),
    "ferrous_salts" to listOf("ಫೆರಸ್ ಲವಣಗಳು", "फेरस साल्ट्स"),
    "fluconazole" to listOf("ಫ್ಲುಕೋನಜೋಲ್", "फ्लुकोनाज़ोल"),
    "fludrocortisone" to listOf("ಫ್ಲುಡ್ರೊಕಾರ್ಟಿಸೋನ್", "फ्लुड्रोकोर्टिसोन"),
    "fluoxetine" to listOf("ಫ್ಲುಆಕ್ಸೆಟಿನ್", "फ्लुओक्सेटिन"),
    "folic_acid" to listOf("ಫೋಲಿಕ್ ಆಮ್ಲ", "फोलिक एसिड"),
    "furosemide" to listOf("ಫ್ಯುರೋಸೆಮೈಡ್", "फ्यूरोसेमाइड"),
    "gefitinib" to listOf("ಗೆಫಿಟಿನಿಬ್", "गेफिटिनिब"),
    "gentian_violet" to listOf("ಜೆನ್ಶಿಯನ್ ವೈಲೆಟ್", "जेंशियन वायलेट"),
    "glimepiride" to listOf("ಗ್ಲಿಮೆಪಿರೈಡ್", "ग्लिमेपिराइड"),
    "glycerin" to listOf("ಗ್ಲಿಸರಿನ್", "ग्लिसरीन"),
    "griseofulvin" to listOf("ಗ್ರಿಸಿಯೋಫುಲ್ವಿನ್", "ग्रिसियोफुल्विन"),
    "haloperidol" to listOf("ಹ್ಯಾಲೊಪೆರಿಡಾಲ್", "हैलोपेरिडोल"),
    "hydrochlorothiazide" to listOf("ಹೈಡ್ರೋಕ್ಲೋರೋಥಿಯಾಜೈಡ್", "हाइड्रोक्लोरोथियाज़ाइड"),
    "hydrocortisone" to listOf("ಹೈಡ್ರೋಕಾರ್ಟಿಸೋನ್", "हाइड्रोकोर्टिसोन"),
    "hydroxychloroquine" to listOf("ಹೈಡ್ರಾಕ್ಸಿಕ್ಲೋರೋಕ್ವಿನ್", "हाइड्रॉक्सीक्लोरोक्विन"),
    "hydroxyurea" to listOf("ಹೈಡ್ರಾಕ್ಸಿಯೂರಿಯಾ", "हाइड्रॉक्सीयूरिया"),
    "ibuprofen" to listOf("ಐಬುಪ್ರೊಫೆನ್", "आइबुप्रोफेन", "ಇಬುಪ್ರೊಫೆನ್", "इबुप्रोफेन"),
    "imatinib" to listOf("ಇಮಾಟಿನಿಬ್", "इमैटिनिब"),
    "ipratropium" to listOf("ಇಪ್ರಾಟ್ರೋಪಿಯಂ", "इप्राट्रोपियम"),
    "isoflurane" to listOf("ಐಸೋಫ್ಲುರೇನ್", "आइसोफ्लुरेन"),
    "isoniazid" to listOf("ಐಸೋನಿಯಾಜಿಡ್", "आइसोनियाज़िड"),
    "isosorbide_dinitrate" to listOf("ಐಸೋಸಾರ್ಬೈಡ್ ಡೈನೈಟ್ರೇಟ್", "आइसोसॉर्बाइड डाइनाइट्रेट"),
    "ispaghula" to listOf("ಇಸಬ್ಗೋಲ್", "इसबगोल"),
    "itraconazole" to listOf("ಇಟ್ರಾಕೋನಜೋಲ್", "इट्राकोनाज़ोल"),
    "ivermectin" to listOf("ಐವರ್ಮೆಕ್ಟಿನ್", "आइवरमेक्टिन"),
    "labetalol" to listOf("ಲ್ಯಾಬೆಟಾಲೋಲ್", "लैबेटालोल"),
    "lactulose" to listOf("ಲ್ಯಾಕ್ಟುಲೋಸ್", "लैक्टुलोज"),
    "lamivudine" to listOf("ಲ್ಯಾಮಿವುಡಿನ್", "लैमिवुडिन"),
    "latanoprost" to listOf("ಲ್ಯಾಟಾನೊಪ್ರೋಸ್ಟ್", "लैटानोप्रोस्ट"),
    "lenalidomide" to listOf("ಲೆನಾಲಿಡೊಮೈಡ್", "लेनालिडोमाइड"),
    "letrozole" to listOf("ಲೆಟ್ರೋಜೋಲ್", "लेट्रोज़ोल"),
    "levetiracetam" to listOf("ಲೆವೆಟಿರಾಸೆಟಮ್", "लेवेटिरासेटम"),
    "levodopa_carbidopa" to listOf("ಲೆವೊಡೋಪಾ + ಕಾರ್ಬಿಡೋಪಾ", "लेवोडोपा + कार्बिडोपा"),
    "levofloxacin" to listOf("ಲೆವೊಫ್ಲೋಕ್ಸಾಸಿನ್", "लेवोफ्लोक्सासिन"),
    "levonorgestrel" to listOf("ಲೆವೊನಾರ್ಜೆಸ್ಟ್ರೆಲ್", "लेवोनॉरजेस्ट्रेल"),
    "levothyroxine" to listOf("ಲೆವೊಥೈರಾಕ್ಸಿನ್", "लेवोथायरॉक्सिन"),
    "lignocaine" to listOf("ಲಿಗ್ನೋಕೇನ್", "लिग्नोकेन"),
    "linezolid" to listOf("ಲಿನೆಜೋಲಿಡ್", "लिनेज़ोलिड"),
    "lithium" to listOf("ಲಿಥಿಯಂ", "लिथियम"),
    "loperamide" to listOf("ಲೋಪೆರಮೈಡ್", "लोपेरामाइड"),
    "lopinavir_ritonavir" to listOf("ಲೋಪಿನಾವಿರ್ + ರಿಟೋನಾವಿರ್", "लोपिनाविर + रिटोनाविर"),
    "lorazepam" to listOf("ಲೋರಾಜೆಪಾಮ್", "लोराज़ेपाम"),
    "mebendazole" to listOf("ಮೆಬೆಂಡಜೋಲ್", "मेबेंडाज़ोल"),
    "medroxyprogesterone" to listOf("ಮೆಡ್ರಾಕ್ಸಿಪ್ರೊಜೆಸ್ಟೆರೋನ್", "मेड्रॉक्सीप्रोजेस्टेरोन"),
    "mefenamic_acid" to listOf("ಮೆಫೆನಾಮಿಕ್ ಆಮ್ಲ", "मेफेनैमिक एसिड"),
    "mefloquine" to listOf("ಮೆಫ್ಲೋಕ್ವಿನ್", "मेफ्लोक्विन"),
    "mercaptopurine" to listOf("ಮರ್ಕ್ಯಾಪ್ಟೊಪ್ಯುರಿನ್", "मर्कैप्टोप्यूरिन"),
    "mesalazine" to listOf("ಮೆಸಲಾಜಿನ್", "मेसालाज़िन"),
    "metformin" to listOf("ಮೆಟ್‌ಫಾರ್ಮಿನ್", "मेटफॉर्मिन", "ಮೆಟ್ಫಾರ್ಮಿನ್", "मेटफार्मिन"),
    "methotrexate" to listOf("ಮೆಥೊಟ್ರೆಕ್ಸೇಟ್", "मेथोट्रेक्सेट"),
    "methylergometrine" to listOf("ಮೀಥೈಲ್ ಎರ್ಗೋಮೆಟ್ರಿನ್", "मेथिल एर्गोमेट्रिन"),
    "metoclopramide" to listOf("ಮೆಟೊಕ್ಲೋಪ್ರಮೈಡ್", "मेटोक्लोप्रामाइड"),
    "metoprolol" to listOf("ಮೆಟೊಪ್ರೋಲೋಲ್", "मेटोप्रोलोल"),
    "metronidazole" to listOf("ಮೆಟ್ರೊನಿಡಜೋಲ್", "मेट्रोनिडाज़ोल"),
    "midazolam" to listOf("ಮಿಡಾಜೋಲಾಮ್", "मिडाज़ोलाम"),
    "mifepristone" to listOf("ಮಿಫೆಪ್ರಿಸ್ಟೋನ್", "मिफेप्रिस्टोन"),
    "miltefosine" to listOf("ಮಿಲ್ಟೆಫೋಸಿನ್", "मिल्टेफोसिन"),
    "misoprostol" to listOf("ಮಿಸೊಪ್ರೊಸ್ಟೋಲ್", "मिसोप्रोस्टोल"),
    "montelukast" to listOf("ಮಾಂಟೆಲುಕಾಸ್ಟ್", "मॉन्टेलुकास्ट"),
    "morphine" to listOf("ಮಾರ್ಫಿನ್", "मॉर्फिन"),
    "moxifloxacin" to listOf("ಮಾಕ್ಸಿಫ್ಲೋಕ್ಸಾಸಿನ್", "मोक्सीफ्लोक्सासिन"),
    "mupirocin" to listOf("ಮ್ಯುಪಿರೋಸಿನ್", "म्यूपिरोसिन"),
    "mycophenolate_mofetil" to listOf("ಮೈಕೋಫೆನೋಲೇಟ್ ಮೊಫೆಟಿಲ್", "माइकोफेनोलेट मोफेटिल"),
    "n_acetylcysteine" to listOf("ಎನ್ ಅಸೆಟೈಲ್ಸಿಸ್ಟೀನ್", "एन एसिटिलसिस्टीन"),
    "natamycin" to listOf("ನಟಾಮೈಸಿನ್", "नैटामाइसिन"),
    "nevirapine" to listOf("ನೆವಿರಾಪಿನ್", "नेविरापिन"),
    "nicotine_replacement_therapy" to listOf("ನಿಕೋಟಿನ್ ರಿಪ್ಲೇಸ್ಮೆಂಟ್ ಥೆರಪಿ", "निकोटिन रिप्लेसमेंट थेरेपी"),
    "nifedipine" to listOf("ನಿಫೆಡಿಪಿನ್", "निफेडिपिन"),
    "nitrofurantoin" to listOf("ನೈಟ್ರೋಫ್ಯುರಾಂಟೊಯಿನ್", "नाइट्रोफ्यूरैन्टोइन"),
    "norethisterone" to listOf("ನೊರೆಥಿಸ್ಟೆರೋನ್", "नोरेथिस्टेरोन"),
    "nystatin" to listOf("ನಿಸ್ಟಾಟಿನ್", "निस्टैटिन"),
    "omeprazole" to listOf("ಒಮೆಪ್ರಜೋಲ್", "ओमेप्राज़ोल"),
    "ondansetron" to listOf("ಒಂಡಾನ್ಸೆಟ್ರಾನ್", "ओन्डैनसेट्रॉन"),
    "paracetamol" to listOf("ಪ್ಯಾರಾಸಿಟಮಾಲ್", "पैरासिटामोल", "ಪ್ಯಾರಾಸೆಟಮಾಲ್", "ಪಾರಾಸಿಟಮಾಲ್", "ಪ್ಯಾರಸಿಟಮಾಲ್", "ಪ್ಯಾರಸಿಟಮೋಲ್", "ಪ್ಯಾರಾಸಿಟಾಮಾಲ್", "ಪ್ಯಾರಾಸಿಟಾಮೋಲ್", "पेरासिटामोल", "पारासिटामोल", "पैरासेटामोल", "पेरासेटामोल", "परासिटामोल", "ಅಸೆಟಾಮಿನೋಫೆನ್", "एसिटामिनोफेन"),
    "penicillamine" to listOf("ಪೆನಿಸಿಲಮಿನ್", "पेनिसिलामिन"),
    "permethrin" to listOf("ಪರ್ಮೆಥ್ರಿನ್", "परमेथ्रिन"),
    "phenobarbitone" to listOf("ಫೆನೋಬಾರ್ಬಿಟೋನ್", "फेनोबार्बिटोन"),
    "phenoxymethyl_penicillin" to listOf("ಫೀನಾಕ್ಸಿಮೀಥೈಲ್ ಪೆನಿಸಿಲಿನ್", "फेनॉक्सीमेथिलपेनिसिलिन"),
    "phenylephrine" to listOf("ಫೆನೈಲೆಫ್ರಿನ್", "फेनिलेफ्रिन"),
    "phenytoin" to listOf("ಫೆನಿಟೋಯಿನ್", "फेनिटोइन"),
    "phytomenadione" to listOf("ಫೈಟೊಮೆನಾಡಿಯೋನ್", "फाइटोमेनाडायोन"),
    "pilocarpine" to listOf("ಪೈಲೋಕಾರ್ಪಿನ್", "पाइलोकार्पिन"),
    "povidone_iodine" to listOf("ಪೊವಿಡೋನ್ ಅಯೋಡಿನ್", "पोविडोन आयोडीन"),
    "praziquantel" to listOf("ಪ್ರಾಜಿಕ್ವಾಂಟೆಲ್", "प्राज़िक्वांटेल"),
    "prednisolone" to listOf("ಪ್ರೆಡ್ನಿಸೋಲೋನ್", "प्रेडनिसोलोन"),
    "primaquine" to listOf("ಪ್ರೈಮಾಕ್ವಿನ್", "प्राइमाक्विन"),
    "proparacaine" to listOf("ಪ್ರೊಪ್ಯಾರಕೇನ್", "प्रोपैराकेन"),
    "propranolol" to listOf("ಪ್ರೊಪ್ರಾನೊಲೋಲ್", "प्रोप्रानोलोल"),
    "pyrazinamide" to listOf("ಪೈರಾಜಿನಮೈಡ್", "पाइराज़िनामाइड"),
    "quinine" to listOf("ಕ್ವಿನಿನ್", "क्विनिन"),
    "raltegravir" to listOf("ರಾಲ್ಟೆಗ್ರಾವಿರ್", "राल्टेग्राविर"),
    "ramipril" to listOf("ರಾಮಿಪ್ರಿಲ್", "रैमिप्रिल"),
    "ribavirin" to listOf("ರಿಬಾವಿರಿನ್", "रिबाविरिन"),
    "rifampicin" to listOf("ರಿಫಾಂಪಿಸಿನ್", "रिफैम्पिसिन"),
    "risperidone" to listOf("ರಿಸ್ಪೆರಿಡೋನ್", "रिसपेरिडोन"),
    "ritonavir" to listOf("ರಿಟೋನಾವಿರ್", "रिटोनाविर"),
    "salbutamol" to listOf("ಸಾಲ್ಬುಟಮಾಲ್", "साल्बुटामोल"),
    "salicylic_acid" to listOf("ಸ್ಯಾಲಿಸಿಲಿಕ್ ಆಮ್ಲ", "सैलिसिलिक एसिड"),
    "sevoflurane" to listOf("ಸೆವೊಫ್ಲುರೇನ್", "सेवोफ्लुरेन"),
    "silver_sulfadiazine" to listOf("ಸಿಲ್ವರ್ ಸಲ್ಫಾಡಯಾಜಿನ್", "सिल्वर सल्फाडायाज़िन"),
    "sodium_valproate" to listOf("ಸೋಡಿಯಂ ವಾಲ್ಪ್ರೊಯೇಟ್", "सोडियम वैल्प्रोएट"),
    "sofosbuvir" to listOf("ಸೊಫೋಸ್ಬುವಿರ್", "सोफोसबुविर"),
    "spironolactone" to listOf("ಸ್ಪೈರೊನೊಲ್ಯಾಕ್ಟೋನ್", "स्पाइरोनोलैक्टोन"),
    "sulfasalazine" to listOf("ಸಲ್ಫಾಸಲಾಜಿನ್", "सल्फासालाज़िन"),
    "sumatriptan" to listOf("ಸುಮಾಟ್ರಿಪ್ಟಾನ್", "सुमाट्रिप्टान"),
    "tacrolimus" to listOf("ಟ್ಯಾಕ್ರೋಲಿಮಸ್", "टैक्रोलिमस"),
    "tamoxifen" to listOf("ಟ್ಯಾಮಾಕ್ಸಿಫೆನ್", "टैमोक्सिफेन"),
    "telmisartan" to listOf("ಟೆಲ್ಮಿಸಾರ್ಟನ್", "टेल्मिसार्टन"),
    "temozolomide" to listOf("ಟೆಮೊಜೋಲೊಮೈಡ್", "टेमोज़ोलोमाइड"),
    "tenofovir_lamivudine" to listOf("ಟೆನೊಫೊವಿರ್ + ಲ್ಯಾಮಿವುಡಿನ್", "टेनोफोविर + लैमिवुडिन"),
    "tenofovir_lamivudine_efavirenz" to listOf("ಟೆನೊಫೊವಿರ್ + ಲ್ಯಾಮಿವುಡಿನ್ + ಎಫಾವಿರೆಂಜ್", "टेनोफोविर + लैमिवुडिन + एफाविरेंज़"),
    "tenofovir_alafenamide" to listOf("ಟೆನೊಫೊವಿರ್ ಅಲಾಫೆನಮೈಡ್", "टेनोफोविर अलाफेनामाइड"),
    "tenofovir_disoproxil" to listOf("ಟೆನೊಫೊವಿರ್ ಡಿಸೊಪ್ರಾಕ್ಸಿಲ್", "टेनोफोविर डिसोप्रोक्सिल"),
    "terbinafine" to listOf("ಟರ್ಬಿನಾಫಿನ್", "टर्बिनाफिन"),
    "thalidomide" to listOf("ಥಾಲಿಡೊಮೈಡ್", "थैलिडोमाइड"),
    "timolol" to listOf("ಟಿಮೋಲೋಲ್", "टिमोलोल"),
    "tiotropium" to listOf("ಟಿಯೋಟ್ರೋಪಿಯಂ", "टियोट्रोपियम"),
    "tramadol" to listOf("ಟ್ರಾಮಡಾಲ್", "ट्रामाडोल"),
    "tranexamic_acid" to listOf("ಟ್ರಾನೆಕ್ಸಾಮಿಕ್ ಆಮ್ಲ", "ट्रानेक्सामिक एसिड"),
    "trihexyphenidyl" to listOf("ಟ್ರೈಹೆಕ್ಸಿಫೆನಿಡಿಲ್", "ट्राइहेक्सीफेनिडिल"),
    "tropicamide" to listOf("ಟ್ರೋಪಿಕಾಮೈಡ್", "ट्रोपिकामाइड"),
    "valganciclovir" to listOf("ವಾಲ್ಗ್ಯಾನ್ಸಿಕ್ಲೋವಿರ್", "वैल्गैनसाइक्लोविर"),
    "vancomycin" to listOf("ವ್ಯಾಂಕೋಮೈಸಿನ್", "वैनकोमाइसिन"),
    "verapamil" to listOf("ವೆರಾಪಮಿಲ್", "वेरापामिल"),
    "warfarin" to listOf("ವಾರ್ಫರಿನ್", "वारफारिन", "वार्फरिन"),
    "xylometazoline" to listOf("ಕ್ಸೈಲೊಮೆಟಾಜೋಲಿನ್", "ज़ाइलोमेटाज़ोलिन"),
    "zidovudine" to listOf("ಜಿಡೋವುಡಿನ್", "ज़िडोवुडिन"),
    "zidovudine_lamivudine" to listOf("ಜಿಡೋವುಡಿನ್ + ಲ್ಯಾಮಿವುಡಿನ್", "ज़िडोवुडिन + लैमिवुडिन"),
    "zinc_sulphate" to listOf("ಜಿಂಕ್ ಸಲ್ಫೇಟ್", "ज़िंक सल्फेट"),
    "zolpidem" to listOf("ಜೋಲ್ಪಿಡೆಮ್", "ज़ोल्पिडेम"),
)

internal fun localName(id: String, lang: String): String? = when (lang) {
    "kn" -> searchNames[id]?.get(0)
    "hi" -> searchNames[id]?.get(1)
    else -> null
}

private val punctuation = Regex("[^\\p{L}\\p{M}\\p{N}]+")
internal fun searchKey(text: String) = Normalizer.normalize(text.lowercase(), Normalizer.Form.NFD)
    .replace(Regex("\\b(and)\\b"), " ").replace("़", "").replace(punctuation, "")

private fun oneEdit(a: String, b: String): Boolean {
    if (a.length < 5 || kotlin.math.abs(a.length - b.length) > 1) return false
    val i = a.commonPrefixWith(b).length
    return when {
        a.length > b.length -> a.drop(i+1) == b.drop(i)
        a.length < b.length -> a.drop(i) == b.drop(i+1)
        else -> a.drop(i+1) == b.drop(i+1)
    }
}

internal data class Matches(val items: List<Medicine>, val approximate: Boolean = false)

internal class MedicineIndex(meds: List<Medicine>) {
    private val records = meds.map { m ->
        m to (listOf(m.nameIn, m.nameUs, m.nameIn.substringBefore(" (")) + searchNames[m.id].orEmpty())
            .map(::searchKey).filter(String::isNotEmpty).distinct()
    }
    fun find(query: String): Matches {
        if (query.isBlank()) return Matches(records.map { it.first })
        val key = searchKey(query)
        if (key.isEmpty()) return Matches(emptyList())
        val ranked = records.mapNotNull { (m, names) ->
            val score = when {
                key in names -> 0
                names.any { it.startsWith(key) } -> 1
                names.any { key in it } -> 2
                else -> return@mapNotNull null
            }
            score to m
        }.sortedBy { it.first }.map { it.second }
        if (ranked.isNotEmpty()) return Matches(ranked)
        val near = records.filter { (_, names) -> names.any { oneEdit(key, it) } }.map { it.first }
        return Matches(near, near.isNotEmpty())
    }
}
