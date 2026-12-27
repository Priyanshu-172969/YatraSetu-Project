"""
services/catalog_service.py - Bharat Temple Heritage Discovery Metadata
All groupings, collections, and FAQs are grounded strictly in verified active temple records.
"""

REGION_MAP = {
    'Northern India (Phase 1)': {
        'slug': 'north',
        'phase': 'Phase 1: Northern India',
        'summary': '70 verified temples across UP, Delhi, Punjab, Haryana, Rajasthan, Himachal Pradesh, Uttarakhand & Jammu and Kashmir (West Bengal excluded).',
        'states': ['Chandigarh', 'Delhi', 'Haryana', 'Himachal Pradesh', 'Jammu and Kashmir', 'Ladakh', 'Punjab', 'Rajasthan', 'Uttar Pradesh', 'Uttarakhand'],
    },
    'Central & Northeast (Phase 2)': {
        'slug': 'central-northeast',
        'phase': 'Phase 2: Central & Northeast',
        'summary': 'Retained Chandela, Bundela & Shaivite rock-cut temple complexes in Madhya Pradesh and Tripura.',
        'states': ['Arunachal Pradesh', 'Assam', 'Chhattisgarh', 'Madhya Pradesh', 'Manipur', 'Meghalaya', 'Mizoram', 'Nagaland', 'Tripura'],
    },
    'Southern India (Phase 3)': {
        'slug': 'south',
        'phase': 'Phase 3: Southern India',
        'summary': 'Retained Chola, Pallava, Vijayanagara, Hoysala, Chalukya & Kakatiya stone temples across Tamil Nadu, Karnataka, Andhra Pradesh & Telangana.',
        'states': ['Andhra Pradesh', 'Karnataka', 'Kerala', 'Puducherry', 'Tamil Nadu', 'Telangana'],
    },
    'Eastern & Western India (Pending)': {
        'slug': 'pending',
        'phase': 'Pending Regional Expansion',
        'summary': 'Retained national temples across Odisha, Bihar, Jharkhand, West Bengal & Maharashtra held outside Phase 1–3 regional expansion.',
        'states': ['Bihar', 'Goa', 'Gujarat', 'Jharkhand', 'Maharashtra', 'Odisha', 'Sikkim', 'West Bengal'],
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
        'slug': 'jain-sun-architectural-marvels',
        'title': 'Jain Marble, Sun & Gupta Temples',
        'eyebrow': 'Architectural Engineering',
        'summary': 'Translucent marble ceilings at Dilwara and Ranakpur, ancient Sun temples at Martand, Osian, Katarmal & Konark, plus Gupta brick/stone pioneers.',
        'destination_ids': [6, 72, 90, 92, 107, 108, 111, 118, 134],
        'category_hint': 'Jain Temple',
    },
    {
        'slug': 'rock-cut-monolithic-temples',
        'title': 'Rock-Cut & Monolithic Wonders',
        'eyebrow': 'Structural Mastery',
        'summary': 'Top-down basalt and sandstone monoliths from Masrur in the Himalayas to Ellora, Elephanta, Badami, and Unakoti.',
        'destination_ids': [5, 50, 71, 76, 99, 119, 144],
        'category_hint': 'Rock-Cut & Cave Temple',
    },
    {
        'slug': 'southern-temple-treasures',
        'title': 'Southern Dravidian, Hoysala & Chalukya Temples',
        'eyebrow': 'Phase 3 • Retained National',
        'summary': 'Monumental Chola, Pallava, Vijayanagara, Nayaka, Hoysala, and Kakatiya stone temples retained from the national inventory.',
        'destination_ids': [7, 17, 19, 34, 35, 51, 57, 59, 60, 73, 76],
        'category_hint': 'Temple Complex',
    },
    {
        'slug': 'central-east-national-temples',
        'title': 'Central, Eastern & Terracotta Temples',
        'eyebrow': 'Phase 2 & Pending Regional',
        'summary': 'Khajuraho, Orchha, Konark, Jagannath Puri, Mahabodhi, Maluti, Unakoti, and Bishnupur terracotta shrines retained outside Phase 1.',
        'destination_ids': [6, 8, 11, 18, 65, 68, 69, 71],
        'category_hint': 'Temple Complex',
    },
]

FAQS = [
    {
        'q': 'What qualifies as a destination in the YatraSetu Temple Heritage Platform?',
        'a': 'YatraSetu exclusively catalogs verified temples, rock-cut shrines, and temple complexes across Hindu, Jain, Buddhist, and syncretic traditions. Non-temple heritage sites (forts, palaces, national parks, beaches, lakes, stupas, memorials, and unrelated religious monuments) are excluded and logged in docs/TEMPLE_EXCLUSIONS.md.',
    },
    {
        'q': 'How is the national database organised into phases?',
        'a': 'Phase 1 covers exactly 70 verified temples across Northern India (UP, Delhi, Punjab, Haryana, Rajasthan, Himachal Pradesh, Uttarakhand, and Jammu & Kashmir — excluding West Bengal). Qualifying existing temples from Central, Northeast, Southern, Eastern, and Western India (including Bishnupur in West Bengal) remain preserved in the national inventory under their respective phases.',
    },
    {
        'q': 'Are entry fees, darshan timings, and budgets live quotations?',
        'a': 'No. Published entry notes and timings reflect official portals or state tourism references and explicitly indicate where local confirmation is needed. Indicative budgets are preserved only for the 14 retained temples with previously researched 3-hub estimates — no fares are ever fabricated.',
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
    return 'Eastern & Western India (Pending)'


def get_collection_by_slug(slug):
    for col in CURATED_COLLECTIONS:
        if col['slug'] == slug:
            return col
    return None
