# Darija voice ordering pilot

Start the local workstation with `sh deployment/start-voice-pilot.sh`. The launcher uses the multilingual Whisper model saved under `data/models/` and FFmpeg. Open [the local chat](http://127.0.0.1:8024/).

In a fresh **Nouvelle commande**, click the microphone and speak the order. The composer requests a new offline transcript from the recorded audio when a chunk is available and the transcriber is idle. Click **Arrêter** to finish and wait for the final pass. Darija appears in Latin letters. Save the first transcript for scoring. Review it before sending and check the resulting selections and quantities. Leave the order in draft. If a case asks for clarification, record what the app proposes before choosing a SKU.

Use three Moroccan Darija speakers for eight prompts each. Start with a quiet room, then include typical counter noise. Ask speakers to use their everyday pronunciation and pacing. Use the sample catalogue orders below and keep recordings with the testers. Record the results locally without customer names or contact details.

| Case | Say aloud | Expected SKU and quantity |
| --- | --- | --- |
| 01 | Salam, bghit khmsa dyal savon Novobac. | 2102 × 5 |
| 02 | Aafak, 3tini jouj dyal Cystiphane lotion cent vingt-cinq millilitres. | 630 × 2 |
| 03 | Bghit tlata dyal Uriage huile lavante cinq cents millilitres. | 108336 × 3 |
| 04 | Aafak wahd savon bébé Mustela cent grammes. | 108479 × 1 |
| 05 | Sift lia rb3a dyal Avène Cicalfate multiprotection SPF cinquante plus trente millilitres. | 116082 × 4 |
| 06 | Bghit setta dyal Acniben mousse nettoyante cent cinquante millilitres. | 114679 × 6 |
| 07 | Aafak sb3a dyal Lipikar gel lavant quatre cents millilitres. | 1209 × 7 |
| 08 | 3tini tmnya dyal Lipikar huile lavante AP quatre cents millilitres. | 9172 × 8 |
| 09 | Deux savons Novobac et trois lotions Cystiphane cent vingt-cinq millilitres. | 2102 × 2 and 630 × 3 |
| 10 | Bghit jouj Uriage huile lavante cinq cents, w tlata savon Novobac. | 108336 × 2 and 2102 × 3 |
| 11 | Cystiphane shampooing antichute deux cents millilitres, cinq unités. | 8811 × 5 |
| 12 | Aafak khmsa Cystiphane lotion antichute cent vingt-cinq, machi shampooing. | 630 × 5 |
| 13 | 3tini tlata dyal Lipikar lait urée dix plus, quatre cents millilitres. | 110237 × 3 |
| 14 | Salam, juj Lipikar gel lavant quatre cents, w wahd Lipikar huile lavante AP quatre cents. | 1209 × 2 and 9172 × 1 |
| 15 | Uriage huile lavante cinq cents millilitres, cinq pièces. | 108336 × 5 |
| 16 | Bghit 3chra dyal savon Mustela bébé cent grammes, w jouj savon Novobac. | 108479 × 10 and 2102 × 2 |
| 17 | Aafak bghit Novobac, khmsa. | Ask which Novobac SKU |
| 18 | Sift lia jouj dyal Cystiphane. | Ask which Cystiphane SKU |
| 19 | Bghit tlata dyal Lipikar, quatre cents millilitres. | Ask which Lipikar formulation |
| 20 | Aafak, savon Novobac. | Ask or show the quantity for explicit review |
| 21 | Trois Uriage huile lavante cinq cents. La, jouj seulement. | 108336 × 2 or ask about the correction |
| 22 | Bghit setta dyal Uriage huile lavante cinq cents. | 108336 × 6 requested. With a stock snapshot of 5, confirmation must be blocked |
| 23 | Je voudrais une unité de Defence Sun spray transparent deux cents millilitres. | 115407 × 1 requested. With zero stock, confirmation must be blocked |
| 24 | بغيت خمسة ديال صابون نوفوباك وجوج لوشن سيستيفان مية وخمسة وعشرين ميليلتر. | 2102 × 5 and 630 × 2 |

Capture case ID, speaker alias, background noise, first transcript, any correction, proposed SKU and quantity, and whether clarification or a stock warning appeared. Report exact SKU-and-quantity accuracy on cases with a clear answer. Track wrong suggestions and missed clarifications separately. Record transcription failures even if the tester fixes the text before sending.

## Local smoke test

Two synthetic clips reached the transcription endpoint and produced editable text in about 20–42 seconds. The French voice rendered Cystiphane as “6 Stéphane” and the Arabic voice split Novobac into “نوفو بك”. Neither transcript produced the intended SKU and quantity when submitted verbatim. These clips exercise the pipeline. The accuracy pilot uses recordings from Moroccan Darija speakers.

## Compare with Google Chirp 3

Chirp 3 is an opt-in localhost option. Use a Google Cloud project approved for the pilot with Speech-to-Text enabled, billing configured, and Application Default Credentials authorized for recognition and quota use. Set the project ID and start the same launcher.

```sh
EXPRESS_TRANSCRIPTION_PROVIDER=chirp3 \
EXPRESS_GOOGLE_CLOUD_PROJECT=your-pilot-project-id \
sh deployment/start-voice-pilot.sh
```

The microphone starts recording directly after any browser permission prompt. Chirp 3 receives one request in the EU region after each recording stops, with a 60-second clip limit. It uses Moroccan Arabic for Darija, French for the alternate setting, and a small set of pharmacy phrase hints. Darija text uses the same Latin-letter conversion as the offline pilot. Restart without these settings to return to Whisper and its incremental transcription. Use the same clips to compare SKU, quantity, clarification, and latency.

## Hosted simulator transcription

The hosted simulator can use Chirp 3 in the EU region with a dedicated Google Cloud test project. Enable Speech-to-Text V2 and grant a dedicated service account permission to recognize speech. Set `EXPRESS_HOSTED_CHIRP_PROJECT` to that project ID and store the service-account JSON as the sensitive, server-only Vercel environment variable `EXPRESS_HOSTED_CHIRP_CREDENTIALS`. Deploy with those variables available at runtime.

The hosted route sends audio to Google only after recording stops. The simulator accepts recordings up to 60 seconds and 1 MB, and presents editable transcription before the customer sends the message. Voice transcription uses its own cloud identity. Order processing remains simulated.
