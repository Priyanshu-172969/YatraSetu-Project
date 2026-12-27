"""
services/catalog_service.py - Bharat Temple Heritage Discovery Metadata (Phase 1: Northern India)
All groupings, curated collections, and FAQs reference strictly the 70 active Phase 1 IDs.
"""

REGION_MAP = {
    'Phase 1: Northern India': {
        'slug': 'north',
        'phase': 'Phase 1: Northern India',
        'summary': '70 verified temples across UP, Delhi, Punjab, Haryana, Rajasthan, Himachal Pradesh, Uttarakhand & Jammu and Kashmir (West Bengal excluded).',
        'states': ['Chandigarh', 'Delhi', 'Haryana', 'Himachal Pradesh', 'Jammu and Kashmir', 'Ladakh', 'Punjab', 'Rajasthan', 'Uttar Pradesh', 'Uttarakhand'],
    },
    'Phase 2: Central, Northeast & Islands': {
        'slug': 'central-northeast-islands',
        'phase': 'Phase 2: Central, Northeast & Islands',
        'summary': 'Planned future regional expansion covering Central India, Northeast India, Maharashtra, Andaman & Nicobar Islands, and Lakshadweep.',
        'states': ['Andaman and Nicobar Islands', 'Arunachal Pradesh', 'Assam', 'Chhattisgarh', 'Dadra and Nagar Haveli and Daman and Diu', 'Lakshadweep', 'Madhya Pradesh', 'Maharashtra', 'Manipur', 'Meghalaya', 'Mizoram', 'Nagaland', 'Sikkim', 'Tripura'],
    },
    'Phase 3: Southern India': {
        'slug': 'south',
        'phase': 'Phase 3: Southern India',
        'summary': 'Planned future regional expansion covering Andhra Pradesh, Karnataka, Kerala, Puducherry, Tamil Nadu, and Telangana.',
        'states': ['Andhra Pradesh', 'Karnataka', 'Kerala', 'Puducherry', 'Tamil Nadu', 'Telangana'],
    },
    'Phase 4: Miscellaneous & West Bengal': {
        'slug': 'east-west-bengal',
        'phase': 'Phase 4: Miscellaneous & West Bengal',
        'summary': 'Planned future regional expansion covering West Bengal, Odisha, Bihar, Jharkhand, Gujarat, and Goa.',
        'states': ['Bihar', 'Goa', 'Gujarat', 'Jharkhand', 'Odisha', 'West Bengal'],
    },
}

CURATED_COLLECTIONS = [
    {
        'slug': 'north-sacred-shiva',
        'title': 'Himalayan & Gangetic Shiva Sanctums',
        'eyebrow': 'Phase 1 • Shaiva Heritage',
        'summary': 'Jyotirlingas, Panch Kedar heights, ancient Katyuri stone valleys, and Kashmir limestone Shiva shrines across Northern India.',
        'destination_ids': [15, 20, 91, 97, 99, 100, 104, 112, 113, 115, 116, 117, 120, 123, 132, 133, 135, 136, 137, 139, 140, 141, 144, 145, 146],
        'category_hint': 'Shaiva Temple',
    },
    {
        'slug': 'shakti-peethas-devi',
        'title': 'Shakti Peethas & Devi Sanctuaries',
        'eyebrow': 'Phase 1 • Shakta Tradition',
        'summary': 'Hilltop flames, sacred cave shrines, spring sanctuaries, and living Shakti temples from Vindhyachal to Kangra and Kashmir.',
        'destination_ids': [16, 87, 88, 93, 95, 96, 98, 101, 102, 109, 110, 114, 121, 124, 125, 126, 127, 130, 131, 138, 142],
        'category_hint': 'Shakta & Devi Temple',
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
        'a': 'YatraSetu exclusively catalogs verified temples, rock-cut shrines, and temple complexes across Hindu, Jain, Buddhist, and syncretic traditions. Non-temple heritage sites (forts, palaces, national parks, beaches, lakes, stupas, memorials, and unrelated religious monuments) are excluded and logged in docs/TEMPLE_EXCLUSIONS.md.',
    },
    {
        'q': 'What is included in the active Phase 1 catalogue?',
        'a': 'Phase 1 actively presents exactly 70 verified Northern Indian temples across Uttar Pradesh, Delhi, Punjab, Haryana, Rajasthan, Himachal Pradesh, Uttarakhand, and Jammu & Kashmir (West Bengal is excluded from Phase 1). Researched templates and archives for Central/Northeast/Islands (Phase 2), Southern India (Phase 3), and Miscellaneous & West Bengal (Phase 4) are preserved separately for future regional expansion.',
    },
    {
        'q': 'Are entry fees, darshan timings, and budgets live quotations?',
        'a': 'No. Published entry notes and timings reflect official portals or state tourism references and explicitly indicate where local confirmation is needed. Indicative budgets are preserved only for the 3 Phase 1 temples with previously researched 3-hub estimates (Kedarnath, Vaishno Devi, Kashi Vishwanath) — no fares are ever fabricated.',
    },
    {
        'q': 'Where do the temple histories and photographs come from?',
        'a': 'Historical and architectural facts prioritize Archaeological Survey of India (ASI), UNESCO, official temple trusts, state tourism departments, and academic/Wikimedia references. Every local photograph credits its actual Wikimedia Commons creator, licence, and source page.',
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
