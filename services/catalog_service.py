"""
services/catalog_service.py - Bharat Temple Heritage Discovery Metadata (Phases 1–4: 300 Active Temples)
All groupings, curated collections, and FAQs reference strictly active Phase 1 (1..70), Phase 2 (71..140), Phase 3 (141..210), and Phase 4 (211..300) IDs.
"""

REGION_MAP = {
    'Phase 1: Northern India': {
        'slug': 'north',
        'phase': 'Phase 1: Northern India',
        'summary': '70 verified Northern Indian temples (Serial No. 1–70) across UP, Delhi, Punjab, Haryana, Rajasthan, Himachal Pradesh, Uttarakhand & Jammu and Kashmir (West Bengal excluded).',
        'states': ['Chandigarh', 'Delhi', 'Haryana', 'Himachal Pradesh', 'Jammu and Kashmir', 'Ladakh', 'Punjab', 'Rajasthan', 'Uttar Pradesh', 'Uttarakhand'],
    },
    'Phase 2: Central, Maharashtra, Islands & Northeast': {
        'slug': 'central-northeast-islands',
        'phase': 'Phase 2: Central, Maharashtra, Islands & Northeast',
        'summary': '70 verified temples (Serial No. 71–140) across Madhya Pradesh, Chhattisgarh, Maharashtra, Andaman & Nicobar Islands, Assam, Arunachal Pradesh, Meghalaya, Manipur, Sikkim & Tripura (Lakshadweep, Mizoram & Nagaland audited separately).',
        'states': ['Andaman and Nicobar Islands', 'Arunachal Pradesh', 'Assam', 'Chhattisgarh', 'Dadra and Nagar Haveli and Daman and Diu', 'Lakshadweep', 'Madhya Pradesh', 'Maharashtra', 'Manipur', 'Meghalaya', 'Mizoram', 'Nagaland', 'Sikkim', 'Tripura'],
    },
    'Phase 3: Southern India': {
        'slug': 'south',
        'phase': 'Phase 3: Southern India',
        'summary': '70 verified Southern Indian temples (Serial No. 141–210) across Andhra Pradesh (13), Telangana (12), Karnataka (14), Kerala (11), Tamil Nadu (14), and Puducherry (6 — incl. Karaikal & Mahe).',
        'states': ['Andhra Pradesh', 'Karnataka', 'Kerala', 'Puducherry', 'Tamil Nadu', 'Telangana'],
    },
    'Phase 4: Miscellaneous & West Bengal': {
        'slug': 'west-bengal-misc',
        'phase': 'Phase 4: Miscellaneous & West Bengal',
        'summary': '90 verified Hindu temples (Serial No. 211–300) featuring comprehensive West Bengal coverage (40) alongside Odisha (11), Jharkhand (7), Bihar (5), Gujarat (7), Goa (6), Rajasthan (4), Haryana (1), Punjab (2), Assam (5), Nagaland (1), and Dadra & Nagar Haveli and Daman & Diu (1).',
        'states': ['West Bengal', 'Odisha', 'Jharkhand', 'Bihar', 'Gujarat', 'Goa', 'Rajasthan', 'Haryana', 'Punjab', 'Assam', 'Nagaland', 'Dadra and Nagar Haveli and Daman and Diu'],
    },
}

CURATED_COLLECTIONS = [
    {
        'slug': 'west-bengal-hidden-gems',
        'title': 'West Bengal: Hidden Shakti, Shiva & Village Gems',
        'eyebrow': 'Phase 4 • West Bengal Hidden Gems',
        'summary': 'District-level Shakti Peethas, Koch royal brick shrines, Rarh Bengal deuls, and terracotta jewels across Birbhum, Murshidabad, Cooch Behar, Jalpaiguri, Paschim Bardhaman, Bankura, Purulia, Hooghly, and Howrah.',
        'destination_ids': [294, 297, 298, 299, 300, 302, 303, 304, 305, 306, 307, 309, 310, 311, 313, 314, 317, 318, 319, 320, 321, 322, 323, 325, 326],
        'category_hint': None,
    },
    {
        'slug': 'bengal-terracotta-deul-heritage',
        'title': 'Bengal Terracotta, Ratna & Deul Architecture',
        'eyebrow': 'Phase 4 • Bengal Architectural Heritage',
        'summary': 'From the 13-minaret Hangseshwari and 108-shrine Nava Kailash mandala to 17th-century terracotta at-chala masterpieces and early medieval stone and brick rekha-deuls.',
        'destination_ids': [287, 292, 293, 302, 314, 315, 316, 317, 318, 319, 320, 321, 322, 323, 325, 326],
        'category_hint': None,
    },
    {
        'slug': 'north-bengal-koch-heritage',
        'title': 'Ancient Temples of North Bengal & Koch Heritage',
        'eyebrow': 'Phase 4 • Jalpaiguri & Cooch Behar',
        'summary': 'Subterranean Dooars Shiva sanctums, Gupta-Pala archaeological plinths, Baikunthapur forest Shakti shrine, and royal Koch dynasty domed temples.',
        'destination_ids': [303, 304, 305, 306, 307, 308, 309, 310, 311],
        'category_hint': None,
    },
    {
        'slug': 'rarh-bengal-temple-trail',
        'title': 'Temple Heritage of Rarh Bengal',
        'eyebrow': 'Phase 4 • Birbhum, Bardhaman, Bankura & Purulia',
        'summary': 'Geothermal Shiva springs, Tantric riverbanks, early medieval stone clusters, and laterite twins across the red-soil Rarh plateau.',
        'destination_ids': [290, 294, 295, 296, 297, 298, 299, 312, 313, 314, 317, 318, 319, 320, 321, 322, 323],
        'category_hint': None,
    },
    {
        'slug': 'odisha-kalinga-architecture',
        'title': "Odisha's Kalinga Temple Architecture & Shakti Seats",
        'eyebrow': 'Phase 4 • Odisha Heritage',
        'summary': 'From 7th-century Parasurameswar and barrel-vaulted Vaital Deula to hypaethral Hirapur Yoginis, towering Lingaraj, all-chlorite Khiching, and Western Odisha Samaleswari.',
        'destination_ids': [327, 328, 329, 330, 331, 332, 333, 334, 335, 336, 337],
        'category_hint': None,
    },
    {
        'slug': 'jharkhand-sacred-hills-forests',
        'title': "Jharkhand's Sacred Hill, Forest & Jyotirlinga Shrines",
        'eyebrow': 'Phase 4 • Jharkhand Heritage',
        'summary': 'Baidyanath and Basukinath paired pilgrimage, Tantric Rajrappa waterfall confluence, Dewri syncretic tribal priesthood, Tanginath iron trishul, and Pala Itkhori.',
        'destination_ids': [338, 339, 340, 341, 342, 343, 344],
        'category_hint': None,
    },
    {
        'slug': 'bihar-ancient-hindu-shrines',
        'title': 'Ancient Hindu Shrines of Bihar',
        'eyebrow': 'Phase 4 • Bihar Heritage',
        'summary': 'Octagonal 635 CE Mundeshwari, Ahilyabai-rebuilt Vishnupad, Gupta boulder-island Ajgaibinath, Pala Sahasralinga Koteshwarnath, and rediscovered Ashok Dham.',
        'destination_ids': [345, 346, 347, 348, 349],
        'category_hint': None,
    },
    {
        'slug': 'gujarat-sacred-pilgrimage-circuit',
        'title': "Gujarat's Sacred Pilgrimage & Solanki Circuit",
        'eyebrow': 'Phase 4 • Gujarat Heritage',
        'summary': 'Somnath Jyotirlinga, Char Dham Dwarkadhish, Modhera Sun Temple, idol-free Viso Yantra Ambaji, Shamlaji, Rukmini Devi, and hilltop Kalika Mata.',
        'destination_ids': [350, 351, 352, 353, 354, 355, 356],
        'category_hint': None,
    },
    {
        'slug': 'goa-ancient-shiva-devi-temples',
        'title': "Goa's Ancient Shiva & Devi Temples",
        'eyebrow': 'Phase 4 • Goa Heritage',
        'summary': '12th–13th century Kadamba basalt Tambdi Surla, Chhatrapati Shivaji-rebuilt Saptakoteshwar, and Ponda’s iconic Goan-Maratha lamp-tower sanctuaries.',
        'destination_ids': [357, 358, 359, 360, 361, 362],
        'category_hint': None,
    },
    {
        'slug': 'northeast-regional-temples-phase4',
        'title': 'Regional Temples of Sonitpur & Dimapur',
        'eyebrow': 'Phase 4 • Assam & Nagaland',
        'summary': 'Salasthambha, Pala, and Ahom Shaiva-Shakta shrines around Tezpur and Singri paired with Nagaland’s enduring Dimapur Kalibari.',
        'destination_ids': [370, 371, 372, 373, 374, 375],
        'category_hint': None,
    },
    {
        'slug': 'jyotirlingas-north-deccan',
        'title': 'Sacred Jyotirlingas: Himalaya to Somnath',
        'eyebrow': 'Phases 1–4 • Jyotirlinga Circuit',
        'summary': 'Ten active Jyotirlinga sanctums spanning Kedarnath, Kashi Vishwanath, Maharashtra’s five shrines, Srisailam, Baidyanath Dham, and Somnath at Prabhas Patan.',
        'destination_ids': [15, 20, 169, 170, 171, 172, 173, 223, 338, 350],
        'category_hint': 'Shaiva Temple',
    },
    {
        'slug': 'north-sacred-shiva',
        'title': 'Himalayan & Gangetic Shiva Sanctums',
        'eyebrow': 'Phase 1 • Shaiva Heritage',
        'summary': 'Jyotirlingas, Panch Kedar heights, ancient Katyuri stone valleys, and Kashmir limestone Shiva shrines across Northern India.',
        'destination_ids': [15, 20, 91, 97, 99, 100, 104, 112, 113, 115, 116, 117, 120, 123, 132, 133, 135, 136, 137, 139, 140, 141, 144, 145, 146],
        'category_hint': 'Shaiva Temple',
    },
    {
        'slug': 'pancha-bhoota-chola-marvels',
        'title': 'Pancha Bhoota Sthalams & Great Living Chola Temples',
        'eyebrow': 'Phase 3 • Tamil & Telugu Shaivism',
        'summary': 'All five elemental Shiva sanctuaries (Earth, Water, Fire, Wind, Space) paired with the UNESCO-listed Chola stone temples at Darasuram and Gangaikonda Cholapuram.',
        'destination_ids': [217, 267, 268, 270, 271, 272, 273],
        'category_hint': 'Shaiva Temple',
    },
    {
        'slug': 'southern-divya-desams-shakti',
        'title': 'Southern Divya Desams & Ashtadasha Shakti Peethas',
        'eyebrow': 'Phase 3 • Classical Pilgrimage',
        'summary': 'Iconic Vaishnava Divya Desams and revered southern Shakti Peethas stretching from Srirangam and Padmanabhaswamy to Srisailam, Draksharamam, Alampur, and Pithapuram.',
        'destination_ids': [218, 220, 223, 224, 229, 232, 256, 264, 274, 277],
        'category_hint': 'Vaishnava Temple',
    },
    {
        'slug': 'southern-hidden-gems',
        'title': 'Underrated Heritage & Regional Wonders (South)',
        'eyebrow': 'Phase 3 • Hidden Gems',
        'summary': 'Lesser-known architectural masterworks across Southern India: Eastern Chalukya Biccavolu, Pushpagiri, Chaya Someswara, Doddagaddavalli, Varanga Lake Basadi, Itagi, Amruthapura, Narthamalai, Thirunelli, Ananthapura, and Puthalam.',
        'destination_ids': [221, 222, 225, 226, 227, 228, 229, 238, 239, 240, 241, 249, 250, 251, 252, 253, 254, 255, 262, 263, 265, 266, 279, 280, 283, 285, 286],
        'category_hint': 'Temple Complex',
    },
    {
        'slug': 'karnataka-hoysala-chalukya-karavali',
        'title': 'Karnataka: Hoysala, Chalukya & Karavali Temples',
        'eyebrow': 'Phase 3 • Karnataka Heritage',
        'summary': 'UNESCO-listed Halebidu, early Hoysala Doddagaddavalli and Amruthapura, Kalyani Chalukya soapstone marvels at Itagi and Gadag, Varanga Lake Basadi, and coastal Karavali shrines.',
        'destination_ids': [242, 243, 244, 245, 246, 247, 248, 249, 250, 251, 252, 253, 254, 255],
        'category_hint': 'Temple Complex',
    },
    {
        'slug': 'kerala-timber-sacred-groves',
        'title': 'Kerala: Timber Nalambalams, Lake Shrines & Groves',
        'eyebrow': 'Phase 3 • Kerala Heritage',
        'summary': 'Classical Kerala laterite-and-timber sanctuaries from Padmanabhaswamy and Sabarimala to highland Thirunelli, Ananthapura lake shrine, Bharata temple, and the Mannarasala serpent grove.',
        'destination_ids': [256, 257, 258, 259, 260, 261, 262, 263, 264, 265, 266],
        'category_hint': 'Vaishnava Temple',
    },
    {
        'slug': 'tamil-nadu-puducherry-heritage',
        'title': 'Tamil Nadu & Puducherry: Dravidian & Coastal Enclaves',
        'eyebrow': 'Phase 3 • Tamil Nadu & Puducherry',
        'summary': 'Pallava, Early Pandya, Chola, Nayaka, and French-enclave temple heritage across Tamil Nadu, Puducherry, Karaikal, and Mahe.',
        'destination_ids': [267, 268, 269, 270, 271, 272, 273, 274, 275, 276, 277, 278, 279, 280, 281, 282, 283, 284, 285, 286],
        'category_hint': 'Temple Complex',
    },
    {
        'slug': 'telugu-kakatiya-chalukya-circuit',
        'title': 'Andhra Pradesh & Telangana: Kakatiya, Chalukya & Coastal Shrines',
        'eyebrow': 'Phase 3 • Telugu Heritage',
        'summary': 'Star-shaped Kakatiya Trikutalayams, Pancharama and Ashtadasha Shakti Peethas, Nava Narasimha hill shrines, and Godavari confluence temples.',
        'destination_ids': [217, 218, 219, 220, 221, 222, 223, 224, 225, 226, 227, 228, 229, 230, 231, 232, 233, 234, 235, 236, 237, 238, 239, 240, 241],
        'category_hint': 'Temple Complex',
    },
    {
        'slug': 'shakti-peethas-devi',
        'title': 'Shakti Peethas & Devi Sanctuaries',
        'eyebrow': 'Phases 1 & 2 • Shakta Tradition',
        'summary': 'Hilltop flames, cave sanctums, and living Shakti Peethas stretching from Vaishno Devi and Vindhyachal to Dantewada, Kolhapur, Kamakhya, Nartiang, and Tripura Sundari.',
        'destination_ids': [16, 87, 88, 93, 95, 96, 98, 101, 102, 109, 110, 114, 121, 124, 125, 126, 127, 130, 131, 138, 142, 167, 168, 174, 175, 176, 184, 185, 191, 195, 197, 203, 204, 213, 215, 216],
        'category_hint': 'Shakta & Devi Temple',
    },
    {
        'slug': 'yogini-central-india',
        'title': 'Central India: Yogini, Bhumija & Brick Marvels',
        'eyebrow': 'Phase 2 • MP & Chhattisgarh',
        'summary': 'Circular open-sky Yogini temples, Paramara Bhumija spires, Sirpur brick engineering, Bhoramdeo stone carvings, and Bastar royal Shakti heritage.',
        'destination_ids': [147, 148, 149, 150, 151, 152, 153, 154, 155, 156, 157, 158, 159, 160, 161, 162, 163, 164, 165, 166, 167, 168],
        'category_hint': 'Temple Complex',
    },
    {
        'slug': 'hemadpanthi-deccan-marvels',
        'title': 'Hemadpanthi, Basalt & Rock-Cut Maharashtra',
        'eyebrow': 'Phase 2 • Maharashtra Heritage',
        'summary': 'Mortarless Yadava and Shilahara basalt temples, the open-sky Swarga Mandapa at Khidrapur, Rashtrakuta rock-cut Pataleshwar, and historic Maratha pilgrimage seats.',
        'destination_ids': [169, 170, 171, 172, 173, 174, 175, 176, 177, 178, 179, 180, 181, 182, 183, 184, 185, 186],
        'category_hint': 'Shaiva Temple',
    },
    {
        'slug': 'northeast-sacred-heritage',
        'title': 'Sacred Temples of North Eastern India',
        'eyebrow': 'Phase 2 • Seven Sisters & Sikkim',
        'summary': 'Ahom Nilachal domes, Chutia foothill ruins, Jaintia syncretic shrines, Manipuri Vaishnava royal temples, Himalayan river bends, and Manikya char-chala sanctuaries.',
        'destination_ids': [191, 192, 193, 194, 195, 196, 197, 198, 199, 200, 201, 202, 203, 204, 205, 206, 207, 208, 209, 210, 211, 212, 213, 214, 215, 216],
        'category_hint': 'Temple Complex',
    },
    {
        'slug': 'island-frontier-temples',
        'title': 'Island Shrines of Andaman & Nicobar',
        'eyebrow': 'Phase 2 • Bay of Bengal Islands',
        'summary': 'From the 1926 Ross Island-lineage Vetrimalai Murugan temple to modern living community shrines in Port Blair (Sri Vijaya Puram).',
        'destination_ids': [187, 188, 189, 190],
        'category_hint': 'Pilgrimage Shrine',
    },
    {
        'slug': 'vaishnava-braj-ayodhya',
        'title': 'Ayodhya, Braj & Northern Vaishnava Temples',
        'eyebrow': 'Phase 1 • Vaishnava Heritage',
        'summary': 'Modern and historic stone temples from Ram Janmabhoomi and Vrindavan courtyards to Badrinath, Pushkar, and Dogra Jammu.',
        'destination_ids': [81, 82, 83, 84, 85, 86, 89, 90, 94, 103, 105, 106, 122, 129, 143],
        'category_hint': 'Vaishnava Temple',
    },
    {
        'slug': 'jain-sun-gupta-marvels',
        'title': 'Jain Marble, Ancient Sun & Gupta Temples',
        'eyebrow': 'Phase 1 • Architectural Engineering',
        'summary': 'Translucent marble ceilings at Dilwara and Ranakpur, ancient Sun temples at Martand, Osian, and Katarmal, plus Gupta stone and brick pioneers.',
        'destination_ids': [72, 90, 92, 107, 108, 111, 118, 134],
        'category_hint': 'Jain Temple',
    },
    {
        'slug': 'himalayan-char-dham-timber',
        'title': 'Himalayan Char Dham & Kath-Kuni Temples',
        'eyebrow': 'Phase 1 • Mountain Architecture',
        'summary': 'High-altitude Char Dham shrines alongside earthquake-resilient Kath-Kuni deodar timber, pagoda, and monolithic Himalayan stone complexes.',
        'destination_ids': [15, 119, 121, 122, 123, 127, 128, 129, 130, 131, 132, 136],
        'category_hint': 'Temple Complex',
    },
    {
        'slug': 'kashmir-stone-heritage',
        'title': 'Stone, Spring & Cave Shrines of Jammu & Kashmir',
        'eyebrow': 'Phase 1 • Kashmiri & Dogra Heritage',
        'summary': 'Karkota and Utpala ashlar limestone ruins at Martand, Avantipora, Naranag, and Pandrethan alongside Vaishno Devi, Shankaracharya, and Amarnath.',
        'destination_ids': [16, 72, 140, 141, 142, 143, 144, 145, 146],
        'category_hint': 'Temple Complex',
    },
    {
        'slug': 'rajasthan-maru-gurjara',
        'title': 'Maru-Gurjara, Bhumija & Desert Temples of Rajasthan',
        'eyebrow': 'Phase 1 • Rajasthan Heritage',
        'summary': 'Pushkar Brahma temple, Mewar shrines, Osian oasis ruins, Kiradu, Harshnath, Menal, Bhand Deora, and marble Jain architectural marvels.',
        'destination_ids': [103, 104, 105, 106, 107, 108, 109, 110, 111, 112, 113, 114, 115, 116, 117, 118],
        'category_hint': 'Temple Complex',
    },
]

FAQS = [
    {
        'q': 'What qualifies as a destination in the YatraSetu Temple Heritage Platform?',
        'a': 'YatraSetu exclusively catalogs verified temples, rock-cut shrines, and temple complexes across Hindu, Jain, Buddhist, and syncretic traditions. Non-temple heritage sites (forts, palaces, national parks, beaches, lakes, stupas, mosques, churches, memorials, and unrelated monuments) are excluded and logged in docs/TEMPLE_EXCLUSIONS.md.',
    },
    {
        'q': 'What is included in the active 300-temple catalogue (Phases 1–4)?',
        'a': 'Phase 1 (Serial No. 1–70) covers 70 Northern Indian temples. Phase 2 (Serial No. 71–140) covers 70 temples across Central India, Maharashtra, Andaman & Nicobar Islands, and Northeast India. Phase 3 (Serial No. 141–210) covers 70 Southern Indian temples across AP, TS, KA, KL, TN, and Puducherry. Phase 4 (Serial No. 211–300) adds 90 Hindu temples with comprehensive West Bengal coverage (40) plus Odisha, Jharkhand, Bihar, Gujarat, Goa, Rajasthan, Haryana, Punjab, Assam, Nagaland, and DNH & DD. Separate 21-record future-phase archives remain inactive.',
    },
    {
        'q': 'How is serial_no different from destination_id?',
        'a': 'serial_no (1–300) is the public sequential catalogue number used for default browsing order, while destination_id is the permanent internal database primary key preserving saved destinations, trip itineraries, budgets, and stable URLs.',
    },
    {
        'q': 'Are entry fees, darshan timings, and budgets live quotations?',
        'a': 'No. Published entry notes and timings reflect official portals or state tourism references and explicitly indicate where local confirmation is needed. Indicative budgets are preserved only for the 3 temples with previously researched 3-hub estimates (Kedarnath, Vaishno Devi, Kashi Vishwanath) — no fares are ever fabricated.',
    },
    {
        'q': 'Where do the temple histories and photographs come from?',
        'a': 'Historical and architectural facts prioritize Archaeological Survey of India (ASI), official temple trusts, state tourism departments, and district NIC portals. Every local photograph credits its verified Wikimedia Commons creator, free licence, and source URL; temples without an independently verified free-licensed photograph retain a clean fallback.',
    },
]


def get_region_for_state(state_ut):
    if not state_ut:
        return None
    for region_name, info in REGION_MAP.items():
        if state_ut in info['states']:
            return region_name
    return 'Phase 4: Miscellaneous & West Bengal'


def get_collection_by_slug(slug):
    for col in CURATED_COLLECTIONS:
        if col['slug'] == slug:
            return col
    return None


# Canonical State/UT -> (phase, region_group) lookup for all 36 Indian States & UTs
STATE_PHASE_REGION = {
    # Phase 1: Northern India
    'Chandigarh': ('Phase 1: Northern India', 'Northern India'),
    'Delhi': ('Phase 1: Northern India', 'Northern India'),
    'Haryana': ('Phase 1: Northern India', 'Northern India'),
    'Himachal Pradesh': ('Phase 1: Northern India', 'Northern India'),
    'Jammu and Kashmir': ('Phase 1: Northern India', 'Northern India'),
    'Ladakh': ('Phase 1: Northern India', 'Northern India'),
    'Punjab': ('Phase 1: Northern India', 'Northern India'),
    'Rajasthan': ('Phase 1: Northern India', 'Northern India'),
    'Uttar Pradesh': ('Phase 1: Northern India', 'Northern India'),
    'Uttarakhand': ('Phase 1: Northern India', 'Northern India'),
    # Phase 2: Central, Maharashtra, Islands & Northeast
    'Madhya Pradesh': ('Phase 2: Central, Maharashtra, Islands & Northeast', 'Central India'),
    'Chhattisgarh': ('Phase 2: Central, Maharashtra, Islands & Northeast', 'Central India'),
    'Maharashtra': ('Phase 2: Central, Maharashtra, Islands & Northeast', 'Maharashtra'),
    'Andaman and Nicobar Islands': ('Phase 2: Central, Maharashtra, Islands & Northeast', 'Andaman and Nicobar Islands'),
    'Lakshadweep': ('Phase 2: Central, Maharashtra, Islands & Northeast', 'Lakshadweep'),
    'Arunachal Pradesh': ('Phase 2: Central, Maharashtra, Islands & Northeast', 'Northeast India'),
    'Assam': ('Phase 2: Central, Maharashtra, Islands & Northeast', 'Northeast India'),
    'Manipur': ('Phase 2: Central, Maharashtra, Islands & Northeast', 'Northeast India'),
    'Meghalaya': ('Phase 2: Central, Maharashtra, Islands & Northeast', 'Northeast India'),
    'Mizoram': ('Phase 2: Central, Maharashtra, Islands & Northeast', 'Northeast India'),
    'Nagaland': ('Phase 2: Central, Maharashtra, Islands & Northeast', 'Northeast India'),
    'Sikkim': ('Phase 2: Central, Maharashtra, Islands & Northeast', 'Northeast India'),
    'Tripura': ('Phase 2: Central, Maharashtra, Islands & Northeast', 'Northeast India'),
    # Phase 3: Southern India
    'Andhra Pradesh': ('Phase 3: Southern India', 'Southern India'),
    'Karnataka': ('Phase 3: Southern India', 'Southern India'),
    'Kerala': ('Phase 3: Southern India', 'Southern India'),
    'Puducherry': ('Phase 3: Southern India', 'Southern India'),
    'Tamil Nadu': ('Phase 3: Southern India', 'Southern India'),
    'Telangana': ('Phase 3: Southern India', 'Southern India'),
    # Phase 4: Miscellaneous & West Bengal
    'West Bengal': ('Phase 4: Miscellaneous & West Bengal', 'West Bengal'),
    'Bihar': ('Phase 4: Miscellaneous & West Bengal', 'Eastern India'),
    'Jharkhand': ('Phase 4: Miscellaneous & West Bengal', 'Eastern India'),
    'Odisha': ('Phase 4: Miscellaneous & West Bengal', 'Eastern India'),
    'Dadra and Nagar Haveli and Daman and Diu': ('Phase 4: Miscellaneous & West Bengal', 'Western India'),
    'Goa': ('Phase 4: Miscellaneous & West Bengal', 'Western India'),
    'Gujarat': ('Phase 4: Miscellaneous & West Bengal', 'Western India'),
}

ALLOWED_STATES = sorted(STATE_PHASE_REGION.keys())

ALLOWED_TEMPLE_CATEGORIES = [
    'Shaiva Temple',
    'Vaishnava Temple',
    'Shakta & Devi Temple',
    'Sun Temple',
    'Jain Temple',
    'Buddhist Temple',
    'Rock-Cut & Cave Temple',
    'Temple Complex',
    'Historic Temple',
    'Brahma Temple',
    'Pilgrimage Shrine',
]


def derive_phase_and_region(state_ut):
    """Derives canonical (phase, region_group) from an official State/UT name."""
    return STATE_PHASE_REGION.get((state_ut or '').strip(), (None, None))
