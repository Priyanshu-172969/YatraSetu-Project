# YatraSetu — Phase 5: Corrections, Source Register & Unresolved Review Items

- **Phase 5 audit scope:** 300 active temple destinations (`serial_no` `1–300`, `destination_id` independent).
- **No database mutations:** MySQL was not touched; `--apply` was NOT executed.
- **No count changes:** Active catalogue stays at exactly **300** destinations (`70 + 70 + 70 + 90`).
- **Geographical coverage:** **32 / 36** States and Union Territories covered. Not currently included (expansion intentionally deferred outside Phase 5): **Mizoram**, **Ladakh**, **Chandigarh**, and **Lakshadweep**.

## Summary of Stage B Corrections

| Metric | Before | After | Delta / Notes |
|---|---:|---:|---|
| Core `place_name` typos fixed | 1 (`#245` ID `321` *Mandi*) | **0** | Fixed to `Radha Govinda Mandir, Cheliyama` (synced in `image_metadata.json`, `IMAGE_CREDITS.md`, `PHASE5_IMAGE_AUDIT.md`) |
| Core `temple_tradition` clarifications | 2 (`317`, `320`) | **0** | Documented uncertain original deity (`317`) & dual Nilamadhab/Nil Mahadeb identity (`320`) |
| Hand-verified factual description rewrites | — | **19** | IDs `15, 16, 20, 72, 106, 155, 156, 157, 232, 268, 317, 320, 341, 344, 348, 362, 373, 375, 376` |
| Short Phase 1 description enrichments | `70/70` < 100w (min `23w`) | `28` < 100w (min **`76w`**) | **43** enriched from verified Wikipedia lead extracts |
| `primary_official_source_url` homepage-only | `289 / 300` | **`244 / 300`** | **45** replaced with verified temple-specific official/gov/ASI/UNESCO/trust URLs |
| `supporting_source_urls` all-homepage-only | `232 / 300` | **`94 / 300`** | **229** upgraded (deep official + exact Wikipedia URLs) |
| Boilerplate `entry_fee_text` refined | 84 bare claims | **0** bare | Added explicit verification caveats for special darshan, camera, and sanctuary fees |
| `opening_hours_text` refined | — | **3** | Site-specific ASI/forest/ritual caveats (`317, 320, 362`) |
| `local_languages` refined | — | **3** | Added `Nagamese` (`375`), `Gujarati` (`376`), regional alignment |
| Confidence: High / Medium / Low | — | **52 / 136 / 112** | High = deep official primary + matched Wikipedia; Low = authority homepage only |

## Core Record Fixes (`destination_core.csv`)

| S.No | ID | Temple | Field | Previous Value | Corrected Value |
|---:|---:|---|---|---|---|
| 241 | 317 | Ichhai Ghosher Deul | `temple_tradition` | Hindu - Shakta / Shaiva (Medieval Brick Rekha Deul) | Hindu - Uncertain Original Affiliation (Shakta Tradition / Shaiva Worship) |
| 244 | 320 | Nilamadhab Temple, Bamira | `temple_tradition` | Hindu - Shaiva (Navaratna Terracotta, WBHC Protected) | Hindu - Shaiva (Active Shiva Linga) & Vaishnava Nameplate (WBHC Protected) |
| 245 | 321 | Radha Govinda Mandir, Cheliyama | `place_name` | Radha Govinda Mandi, Cheliyama | Radha Govinda Mandir, Cheliyama |

## High-Priority Factual, Religious & Administrative Resolution Register

| ID | Temple | Finding & Resolution | Evidence / Authority | Confidence |
|---:|---|---|---|---|
| 107, 108, 118, 250 | Dilwara, Ranakpur, Rishabhdev Kesariyaji, Varanga Kere Basadi | **Retained strictly as Jain Temple classifications** (Kesariyaji's cross-community Bhil/Hindu devotion preserved inside description). | `ignca.gov.in`, `devasthan.rajasthan.gov.in`, Rajasthan Tourism | High |
| 155 | Maladevi Temple, Gyaraspur | **Retained Jain & Brahmanical transitional classification.** Partly rock-cut/partly structural 9th–10th c. Pratihara temple; sanctum houses Jain Tirthankaras (Kalachuri inscription), exterior carries Brahmanical goddess carvings. | ASI & epigraphic literature | High |
| 156 | Gadarmal Temple, Badoh | Verified 9th-c. Gurjara-Pratihara ashtayatana plan with rare **rectangular 42-Yogini** configuration (Paramara modifications & early 20th-c. reassembly caveat noted). | ASI / Wikipedia archaeological survey | Medium |
| 157 | Dashavatara Temple, Badoh | Confirmed **distinct archaeological site** from Dashavatara Temple, Deogarh (ID `90`); ~60 former Hindu/Jain shrines documented by Anne Casile survey across Badoh-Pathari (5th–13th c.). | Commons CC0 field record + Anne Casile survey | Medium |
| 232 | Jogulamba Temple, Alampur | **Replaced wrong Navabrahma photo** with actual Jogulamba gopuram; distinguished active 5th Ashtadasha Shakti Peetha from neighbouring 7th–8th c. Badami Chalukya Navabrahma group & noted PRASAD scheme. | `gadwal.telangana.gov.in`, ASI | High |
| 268 | Ekambareswarar Temple, Kanchipuram | **Replaced mango-tree signboard** with tank/towers exterior; verified **~58.5–59 m (192 ft)** Raja Gopuram height & HR&CE Icon Centre; mango tree age qualified as devotional tradition. | TN HR&CE / Wikipedia | High |
| 284–286 | Thirunallar, Karaikal Ammaiyar, Puthalam (Mahe) | Verified Union Territory **`Puducherry`** enclave assignments (Karaikal & Mahe). | Puducherry official portals | Medium |
| 297 | Akalipur Gupteswari Kali Temple | Verified **`Birbhum`** district (Rampurhat subdivision near Brahmani River), not Murshidabad. | `birbhum.gov.in` | Medium |
| 298 | Attahas Shakti Peetha | Confirmed Dakshindihi, Ketugram II, **`Purba Bardhaman`**; Fullara (Birbhum) dual-identification debate retained transparently. | `purbabardhaman.nic.in` | Medium |
| 317 | Ichhai Ghosher Deul | **Flagged uncertain original deity.** ASI (Kolkata Circle) & Paschim Bardhaman portal date brick rekha deul to **~16th–18th c.** (Dharmamangal 11th-c. Ichhai Ghosh / Bhagabati link labelled folklore; empty sanctum / modern Shiva lingam noted). **Human review item:** confirm whether to retain category as `Shakta & Devi Temple` or switch to `Heritage` / `Shaiva Temple`. | `paschimbardhaman.gov.in/tourist-place/ichhai-ghosher-deul/`, ASI | Medium |
| 320 | Nilamadhab Temple, Bamira | **Resolved conflation flag.** Confirmed ONE single east-facing navaratna brick temple in **Patrasayer block, Bankura**, declared WBHC heritage **2 July 2007**. Decorated with Ramayana & Krishnalila plaques yet actively enshrines a **Shiva Linga** (dual nomenclature Nilamadhab / Nil Mahadeb documented). | `wbhc.in` | Medium |
| 321 | Radha Govinda Mandir, Cheliyama | **Fixed spelling typo** `Mandi` → `Mandir` (1697 CE at-chala brick temple confirmed in WBHC records). | `wbhc.in` | Medium |
| 357–361 | Goa Ponda & Bicholim temples | Verified `South Goa` for Kavlem/Mangeshi/Mardol/Ramnathi and `North Goa` for Bicholim (`360`). | Goa administrative portals | Medium |
| 362 | Mahadeva Temple, Tambdi Surla | **Verified taluka & district.** **Dharbandora taluka** (carved from Sanguem in April 2011; older portals like `nri.goa.gov.in` still cite Sanguem). Under **Goa Notification `No. 16/29/1/2023-Rev-I/3259` (31 Dec 2025)**, assigned to **`Kushavati`** district. Strictly **Hindu Shaiva** (not Jain). | `goa.gov.in`, ASI | High |
| 341 | Tanginath Dham | ASI (Ranchi Circle) broadly dates ruins to **11th–12th c.** (Nagvanshi/Ruxelvanshi/Barwe context). Rust-proof iron trishul & Parashurama legends explicitly qualified as folklore awaiting peer-reviewed metallurgy. | `gumla.nic.in`, ASI | Medium |
| 344 | Amreshwar Dham | Verified Angrabari renamed by Jyotirmath Shankaracharya **Swami Swarupananda Saraswati**; uncorroborated 1978 discovery date explicitly qualified as unverified. | `khunti.nic.in/tourist-place/angrabari-shiv-temple/` | Medium |
| 348 | Baba Koteshwarnath | Pala-era (~8th–12th c.) sandstone carvings & Sahasralinga (traditionally 1,008 miniature lingams) at Morhar–Dardha confluence, Belaganj, Gaya; Dwapara Yuga origin labelled tradition. | `gaya.nic.in`, Bihar Tourism | Medium |
| 373 | Gupteswar Devalaya | Verified **Directorate of Archaeology, Assam** excavation of pre-Ahom 9th–12th c. stone/brick plinths, lintels, Nandi/Hanuman sculptures. Sringi Rishi/Banasura/Kalika Purana claims labelled tradition; Bhutanese/Tibetan frontier claims flagged for primary Directorate confirmation. | Directorate of Archaeology Assam / news reports | Medium |
| 375 | Dimapur Kalibari | Verified **1956 establishment** and **2006 Golden Jubilee** (community library/ambulance expansion noted); dispensary/school operations flagged for trust confirmation. | Community records / `dimapur.nic.in` | Medium |
| 376 | Somnath Mahadev, Dabhel | **19th-c. ascetic's 12-year penance & swayambhu lingam explicitly labelled oral tradition.** 1972–73 reconstruction & mirror-mosaic interior retained; Makar Sankranti fair noted. | Local heritage records / `daman.nic.in` | Medium |

## All {counts['primary_upgraded']} Replaced Primary Official Source URLs

| S.No | ID | Temple | Previous Homepage URL | Verified Deep Official URL | Confidence |
|---:|---:|---|---|---|---|
| 6 | 82 | Banke Bihari Temple | `https://bankebihari.info/` | `https://mathura.nic.in/tourist-place/shri-banke-bihari/` | High |
| 12 | 88 | Vindhyavasini Devi Temple | `https://mirzapur.nic.in/` | `https://mirzapur.nic.in/tourist-place/vindhyachal-dham/` | High |
| 32 | 108 | Ranakpur Jain Temple | `https://www.tourism.rajasthan.gov.in/` | `https://ignca.gov.in/asi_reports/rjpli_156.pdf` | High |
| 33 | 109 | Karni Mata Temple | `https://www.tourism.rajasthan.gov.in/` | `https://www.tourism.rajasthan.gov.in/karni-mata-temple.html` | High |
| 42 | 118 | Rishabhdev Kesariyaji Temple | `https://devasthan.rajasthan.gov.in/` | `https://ignca.gov.in/asi_reports/rjudp180.pdf` | High |
| 44 | 120 | Baijnath Shiva Temple, Kangra | `https://asi.nic.in/` | `https://www.incredibleindia.gov.in/en/himachal-pradesh/kangra/baijnath-temple` | High |
| 53 | 129 | Badrinath Temple | `https://badrinath-kedarnath.gov.in/` | `https://badrinath-kedarnath.gov.in/AboutUs/shri-badrinath.aspx` | High |
| 56 | 132 | Tungnath Temple | `https://uttarakhandtourism.gov.in/` | `https://uttarakhandtourism.gov.in/destination/chopta` | High |
| 67 | 143 | Raghunath Temple, Jammu | `https://jktourism.jk.gov.in/` | `https://jammu.nic.in/tourist-place/raghunath-temple-jammu/` | High |
| 75 | 151 | Sas Bahu Temples, Gwalior | `https://asi.nic.in/` | `https://whc.unesco.org/en/tentativelists/6730/` | High |
| 90 | 166 | Rajiv Lochan Temple, Rajim | `https://www.chhattisgarhtourism.in/` | `https://ignca.gov.in/Asi_data/21581.pdf` | High |
| 93 | 169 | Trimbakeshwar Temple, Nashik | `https://www.trimbakeshwartrust.com/` | `https://nashik.gov.in/tourist-place/trimbakeshwar-temple/` | High |
| 97 | 173 | Parli Vaijnath Temple, Beed | `https://beed.gov.in/` | `https://beed.gov.in/en/tourism/tourist-places/` | High |
| 107 | 183 | Jyotiba Temple, Wadi Ratnagiri | `https://kolhapur.gov.in/` | `https://kolhapur.gov.in/en/jotibahill/` | High |
| 117 | 193 | Navagraha Temple, Guwahati | `https://tourism.assam.gov.in/` | `https://kamrupmetro.assam.gov.in/tourist-place-detail/274` | High |
| 126 | 202 | Malinithan Temple Complex, Likabali | `https://arunachaltourism.com/` | `https://asi.nic.in/Ancient_India/recent_issues/new_series_1/article_14.pdf` | High |
| 137 | 213 | Tripura Sundari Temple, Matabari | `https://tripuratourism.gov.in/` | `https://matabaritemple.in/page/contact/important-contact` | High |
| 147 | 223 | Sri Mallikarjuna Swamy Temple, Srisailam | `https://www.srisailadevasthanam.org/` | `https://tms.ap.gov.in/sslbms/cnt/about-temple` | High |
| 149 | 225 | Antarvedi Lakshmi Narasimha Swamy Temple | `https://tms.ap.gov.in/` | `https://eastgodavari.nic.in/tourism/temples/sri-lakshmi-narasimha-swamy-temple-antharvedi/` | High |
| 154 | 230 | Thousand Pillar Temple, Hanamkonda | `https://asi.nic.in/` | `https://whc.unesco.org/en/tentativelists/5889/` | High |
| 157 | 233 | Yadadri Lakshmi Narasimha Swamy Temple | `https://yadadritemple.telangana.gov.in/` | `https://yadagiriguttatemple.telangana.gov.in/timings/` | High |
| 164 | 240 | Chaya Someswara Temple, Panagal | `https://tourism.telangana.gov.in/` | `https://www.telanganatourism.gov.in/partials/destinations/divine-destinations/nalgonda/chaya-someswara-swamy-temple.html` | High |
| 167 | 243 | Kukke Subramanya Temple | `https://kukke.org/` | `https://itms.kar.nic.in/hrcehome/index_temple.php?tid=21` | High |
| 184 | 260 | Chottanikkara Bhagavathy Temple | `https://www.chottanikkarabhagavathy.org/` | `https://www.incredibleindia.gov.in/en/kerala/kochi/chottanikkara-bhagavathy-temple` | High |
| 188 | 264 | Aranmula Parthasarathy Temple | `https://www.keralatourism.org/` | `https://sabarimala.kerala.gov.in/aranmula-parthasarathy-temple` | High |
| 198 | 274 | Sri Ranganathaswamy Temple, Srirangam | `https://hrce.tn.gov.in/` | `https://whc.unesco.org/en/tentativelists/5894/` | High |
| 204 | 280 | Vijayalaya Choleeswaram Temple, Narthamalai | `https://asi.nic.in/` | `https://www.tnarch.gov.in/Library%20BOOk%20PDF/Damalica%20vol-II.pdf` | High |
| 211 | 287 | Dakshineswar Kali Temple | `https://dakshineshwar.rkmm.org/` | `https://www.incredibleindia.gov.in/en/west-bengal/kolkata/dakshineswar-kali-temple` | High |
| 226 | 302 | Jatar Deul Temple | `https://asi.nic.in/` | `https://www.asikolkata.in/24parga.aspx#JatarDeul` | High |
| 232 | 308 | Madan Mohan Bari Temple | `https://coochbehar.gov.in/` | `https://coochbehar.gov.in/bn/tourist-place/%E0%A6%AE%E0%A6%A6%E0%A6%A8-%E0%A6%AE%E0%A7%8B%E0%A6%B9%E0%A6%A8-%E0%A6%AE%E0%A6%A8%E0%A7%8D%E0%A6%A6%E0%A6%BF%E0%A6%B0/` | High |
| 241 | 317 | Ichhai Ghosher Deul | `https://asi.nic.in/` | `https://paschimbardhaman.gov.in/tourist-place/ichhai-ghosher-deul/` | Medium |
| 242 | 318 | Ekteswar Temple | `https://bankura.gov.in/` | `https://bankura.gov.in/culture-heritage/` | High |
| 258 | 334 | Tara Tarini Temple | `https://odishatourism.gov.in/` | `https://taratarini.nic.in/tt/history.htm` | High |
| 262 | 338 | Baba Baidyanath Dham Temple | `https://babadham.org/` | `https://www.incredibleindia.gov.in/en/jharkhand/deoghar/baba-baidyanath-dham` | High |
| 263 | 339 | Basukinath Temple | `https://dumka.nic.in/` | `https://tourism.jharkhand.gov.in/destinationDetails/81` | High |
| 268 | 344 | Amreshwar Dham Temple | `https://khunti.nic.in/` | `https://khunti.nic.in/tourist-place/angrabari-shiv-temple/` | Medium |
| 275 | 351 | Dwarkadhish Temple, Dwarka | `https://www.dwarkadhish.org/` | `https://www.incredibleindia.gov.in/en/gujarat/dwarka/dwarkadhish-temple` | High |
| 276 | 352 | Ambaji Temple | `https://ambajitemple.in/` | `https://www.gujaratindia.gov.in/Home/ambaji-temple` | High |
| 277 | 353 | Shamlaji Temple | `https://shreeshamlajivishnutemple.org/` | `https://www.shreeshamlajivishnutemple.org/about_temple.html` | High |
| 278 | 354 | Sun Temple, Modhera | `https://asi.nic.in/` | `https://whc.unesco.org/en/tentativelists/6627/` | High |
| 279 | 355 | Rukmini Devi Temple, Dwarka | `https://www.gujarattourism.com/` | `https://www.incredibleindia.gov.in/en/gujarat/dwarka/rukmini-devi-temple` | High |
| 280 | 356 | Kalika Mata Temple, Pavagadh | `https://www.pavagadhtemple.in/` | `https://whc.unesco.org/en/list/1101` | High |
| 283 | 359 | Mahalasa Narayani Temple | `https://mahalasanarayani.in/` | `https://www.mahalasa.org/mahalasa` | High |
| 287 | 363 | Salasar Balaji Temple | `https://shrihanumansevasamiti.com/` | `https://www.tourism.rajasthan.gov.in/salasar-balaji-temple.html` | High |
| 294 | 370 | Haleswar Temple | `https://sonitpur.assam.gov.in/` | `https://sonitpur.assam.gov.in/tourist-place-detail/276` | High |

## Remaining Unresolved & Human-Review Items

1. **17 temples still lack verified free-licensed exterior photos on Wikimedia Commons** (`161, 188, 189, 190, 203, 205, 207, 209, 210, 286, 289, 310, 341, 348, 367, 374, 376`). Clean honest fallbacks remain rendered; owner-supplied licensed photography or future Commons uploads can populate them cleanly.
2. **Low-resolution retained photos needing eventual hi-res replacements:** `93` (`550×413`), `106` (`275×189`), `126` (`600×779`), `139` (`384×429`), `143` (`518×740`), `259` (`552×310`), `262` (`498×348`), `290` (`640×480`), `365` (`770×578`), `375` (`649×467`).
3. **244 primary official URLs still point to authority homepages** (`asi.nic.in`, `wbhc.in`, `tms.ap.gov.in`, `hrce.tn.gov.in`, district NIC portals) because dedicated stable HTTPS official temple subpages were not returned by verified searches/APIs (10 legacy `http://`-only NIC/Devasthan links were kept out of `primary_official_source_url` to preserve HTTPS standards and avoid 404/NXDOMAIN/self-signed TLS errors); **94** supporting sets remain homepage-only.
4. **317 (Ichhai Ghosher Deul) category decision:** Currently retained under `Shakta & Devi Temple` with updated `temple_tradition = Hindu - Uncertain Original Affiliation (Shakta Tradition / Shaiva Worship)`. Human review should decide whether to reclassify as `Temple Complex` / `Shaiva Temple` or keep `Shakta & Devi Temple` reflecting Dharmamangal tradition.
5. **Regional coverage gap:** 32 of 36 States/UTs represented; **Mizoram, Ladakh, Chandigarh, and Lakshadweep** remain outside the active 300-temple catalogue (documented honestly, not fabricated or expanded in Phase 5).
6. **Live visitor data:** Exact special-darshan tariffs, sanctum/garbhagriha timings, sanctuary gate fees (e.g., Tambdi Surla), dress codes, and camera restrictions must always be checked with official temple trusts/ASI/Forest Departments before departure.
7. **HTTP legacy NIC links:** A small number of older Phase 1 NIC/Devasthan URLs use `http://` (e.g., `asi.nic.in/asi_monu_alphalist_jk.asp`, `mansadevi.nic.in/hist.htm`); verify HTTPS redirects periodically.
8. **MySQL import:** Local MySQL remains at `140` active rows (Phases 1–2); `python import_data.py --apply` was NOT run in Phase 5 and awaits separate owner approval.
