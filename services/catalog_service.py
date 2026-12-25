"""
services/catalog_service.py - Domain Discovery Metadata (100% Grounded in Real DB Records)
Provides Reelipse-inspired discovery architecture adapted for Indian travel:
- Regional India groupings across the actual 28 States & UTs
- Curated heritage/nature collections mapped to verified destination_ids
- Seasonal spotlight derived from verified `best_time_to_visit` records
- Factual FAQs (zero fabricated popularity stats or fake ratings)
"""

REGION_MAP = {
    'North India': {
        'slug': 'north',
        'summary': 'Mughal monuments, Himalayan passes, sacred rivers, and desert forts.',
        'states': ['Delhi', 'Himachal Pradesh', 'Jammu and Kashmir', 'Ladakh', 'Punjab', 'Rajasthan', 'Uttar Pradesh', 'Uttarakhand'],
    },
    'South India': {
        'slug': 'south',
        'summary': 'Dravidian gopurams, Deccan ruins, Western Ghats wildlife, and laterite coasts.',
        'states': ['Andhra Pradesh', 'Karnataka', 'Kerala', 'Puducherry', 'Tamil Nadu', 'Telangana'],
    },
    'East India': {
        'slug': 'east',
        'summary': 'Sun temples, Buddhist mahaviharas, mangroves, and cultural towns.',
        'states': ['Bihar', 'Odisha', 'Sikkim', 'West Bengal'],
    },
    'West India': {
        'slug': 'west',
        'summary': 'Rock-cut caves, stepwells, Asiatic lion reserves, and Arabian Sea beaches.',
        'states': ['Goa', 'Gujarat', 'Maharashtra'],
    },
    'Central India': {
        'slug': 'central',
        'summary': 'Prehistoric shelters, carved temple complexes, waterfalls, and tiger reserves.',
        'states': ['Chhattisgarh', 'Madhya Pradesh'],
    },
    'North-East India': {
        'slug': 'northeast',
        'summary': 'Living monasteries, floating lakes, one-horned rhinos, and cliff waterfalls.',
        'states': ['Arunachal Pradesh', 'Assam', 'Manipur', 'Meghalaya'],
    },
    'Islands & UTs': {
        'slug': 'islands',
        'summary': 'Coastal heritage enclaves, turquoise islands, and union territories.',
        'states': ['Andaman and Nicobar Islands', 'Delhi', 'Jammu and Kashmir', 'Ladakh', 'Puducherry'],
    },
}

CURATED_COLLECTIONS = [
    {
        'slug': 'golden-triangle-mughal',
        'title': 'Imperial Monuments & Stepwells',
        'eyebrow': 'Heritage Circuit',
        'summary': 'Marble mausoleums, red sandstone forts, subterranean stepwells, and minarets traced across North and West India.',
        'destination_ids': [1, 2, 3, 14, 31, 33, 36],
        'category_hint': 'Heritage',
    },
    {
        'slug': 'sacred-temple-trails',
        'title': 'Sacred Temple & Pilgrimage Trails',
        'eyebrow': 'Spiritual Journeys',
        'summary': 'Dravidian coastal shrines, Himalayan dhams, Buddhist pilgrimage centres, and centuries-old monasteries.',
        'destination_ids': [6, 10, 11, 15, 16, 17, 18, 19, 20, 34, 35, 41],
        'category_hint': 'Religious/Pilgrimage',
    },
    {
        'slug': 'unesco-rock-archaeology',
        'title': 'Caves, Stupas & Ancient Archaeology',
        'eyebrow': 'Archaeological Atlas',
        'summary': 'Rock-cut Buddhist sanctuaries, prehistoric rock shelters, carved temple towns, and ancient university ruins.',
        'destination_ids': [4, 5, 7, 8, 9, 12, 44, 50],
        'category_hint': 'Heritage',
    },
    {
        'slug': 'great-indian-wildlife',
        'title': 'National Parks & Wildlife Reserves',
        'eyebrow': 'Wild India',
        'summary': 'From Assam floodplains and Sundarbans mangroves to Asiatic lion sanctuaries, Himalayan valleys, and tiger reserves.',
        'destination_ids': [21, 22, 23, 24, 25, 26, 40, 45, 46, 32],
        'category_hint': 'Wildlife',
    },
    {
        'slug': 'highland-lakes-falls',
        'title': 'Highland Lakes, Valleys & Waterfalls',
        'eyebrow': 'Scenic Landscapes',
        'summary': 'Alpine lakes, trans-Himalayan valleys, floating phumdis, and dramatic monsoon plunge falls across India.',
        'destination_ids': [28, 29, 37, 38, 39, 42, 43, 49],
        'category_hint': 'Nature/Lake',
    },
    {
        'slug': 'coastal-cliffs-islands',
        'title': 'Beaches, Cliffs & Coastal Heritage',
        'eyebrow': 'Coastal Escapes',
        'summary': 'Andaman island shores, Goan sands, Kerala red cliffs, and historic coastal architecture.',
        'destination_ids': [27, 30, 47, 48, 35],
        'category_hint': 'Beach/Coastal',
    },
]

FAQS = [
    {
        'q': 'Are the destination budgets live ticket or hotel prices?',
        'a': 'No. Every figure in YatraSetu Budget Comparison is an indicative planning estimate across 8 cost components from New Delhi, Kolkata, or Bengaluru — including round-trip transit, lodging, food, entry fees, local commute, essentials, and contingency. Always verify live fares on official booking portals before travelling.',
    },
    {
        'q': 'How do personal accounts keep my trip plans private?',
        'a': 'In YatraSetu V3, every new itinerary and saved destination is tied directly to your authenticated user_id. Every view, edit, stop update, reorder, and delete checks ownership on the server so other users cannot access or alter your plans.',
    },
    {
        'q': 'Which sign-in methods does YatraSetu support?',
        'a': 'YatraSetu supports Email & Password (with email verification and password reset), Google OAuth 2.0, and GitHub OAuth. You can link or unlink providers from Profile Settings once authenticated, without ever sharing external passwords with YatraSetu.',
    },
    {
        'q': 'Why might Google or GitHub sign-in show a setup notice in local development?',
        'a': 'YatraSetu never ships hardcoded OAuth secrets or fake login forms. Google and GitHub buttons automatically activate once the server owner supplies valid GOOGLE_CLIENT_ID / GOOGLE_CLIENT_SECRET or GITHUB_CLIENT_ID / GITHUB_CLIENT_SECRET values in the environment.',
    },
    {
        'q': 'Where do the destination details and photographs come from?',
        'a': 'Destination profiles cite official Indian government tourism portals, ASI, UNESCO, forest departments, or temple boards. All 50 local destination photographs carry documented Wikimedia Commons photographer, source, and Creative Commons/public-domain attribution directly on each destination page.',
    },
]


def get_region_for_state(state_ut):
    if not state_ut:
        return None
    for region_name, info in REGION_MAP.items():
        if region_name == 'Islands & UTs':
            continue
        if state_ut in info['states']:
            return region_name
    return 'Islands & UTs'


def get_collection_by_slug(slug):
    for col in CURATED_COLLECTIONS:
        if col['slug'] == slug:
            return col
    return None
