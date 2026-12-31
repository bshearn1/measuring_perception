#!/usr/bin/env python3
"""
process_sentences.py

Sentence-level extraction pipeline for Indian foreign policy text corpus.
Reads the source JSON, excludes President records, splits each document into
sentences, detects country mentions (explicit and implied) with ISO 3166-1
alpha-3 codes, and tags India self-references via pronoun/name patterns.

Country detection dictionary combines manually curated terms (country names,
demonyms, capitals, historical names) with patterns from the countrycode
R package (Arel-Bundock, Erickson, and Piber 2018), which provides regex
patterns for 260+ sovereign states and historical entities.

Uses a two-pass country detection strategy for performance:
  1. Single-word terms: tokenize sentence -> dict lookup (O(n) in sentence length)
  2. Multi-word terms: one combined regex pass over the full sentence

Usage:
    python process_sentences.py

Adjust INPUT and OUTPUT paths below before running.
"""

import json, re, os, time

INPUT = "indian_foreign_policy_text.json"
OUTPUT = "indian_foreign_policy_sentences.json"

# ============================================================
# COUNTRY DICTIONARY
# ============================================================

COUNTRIES = {
    "Afghanistan": {"iso3": "AFG", "terms": ["Afghanistan", "Afghan", "Afghans", "Kabul", "Kandahar", "Herat", "Mazar-i-Sharif"]},
    "Albania": {"iso3": "ALB", "terms": ["Albania", "Albanian", "Albanians", "Tirana"]},
    "Algeria": {"iso3": "DZA", "terms": ["Algeria", "Algerian", "Algerians", "Algiers"]},
    "Andorra": {"iso3": "AND", "terms": ["Andorra", "Andorran", "Andorrans"]},
    "Angola": {"iso3": "AGO", "terms": ["Angola", "Angolan", "Angolans", "Luanda"]},
    "Antigua and Barbuda": {"iso3": "ATG", "terms": ["Antigua", "Barbuda", "Antiguan"]},
    "Argentina": {"iso3": "ARG", "terms": ["Argentina", "Argentine", "Argentines", "Argentinian", "Argentinians"]},
    "Armenia": {"iso3": "ARM", "terms": ["Armenia", "Armenian", "Armenians", "Yerevan"]},
    "Australia": {"iso3": "AUS", "terms": ["Australia", "Australian", "Australians", "Canberra", "Sydney", "Melbourne"]},
    "Austria": {"iso3": "AUT", "terms": ["Austria", "Austrian", "Austrians", "Vienna"]},
    "Azerbaijan": {"iso3": "AZE", "terms": ["Azerbaijan", "Azerbaijani", "Azerbaijanis", "Baku"]},
    "Bahamas": {"iso3": "BHS", "terms": ["Bahamas", "Bahamian", "Bahamians", "Nassau"]},
    "Bahrain": {"iso3": "BHR", "terms": ["Bahrain", "Bahraini", "Bahrainis", "Manama"]},
    "Bangladesh": {"iso3": "BGD", "terms": ["Bangladesh", "Bangladeshi", "Bangladeshis", "Dhaka", "Dacca"]},
    "Barbados": {"iso3": "BRB", "terms": ["Barbados", "Barbadian", "Barbadians", "Bridgetown"]},
    "Belarus": {"iso3": "BLR", "terms": ["Belarus", "Belarusian", "Belarusians", "Minsk", "Byelorussia", "Byelorussian", "Byelo"]},
    "Belgium": {"iso3": "BEL", "terms": ["Belgium", "Belgian", "Belgians", "Brussels"]},
    "Belize": {"iso3": "BLZ", "terms": ["Belize", "Belizean", "Belizeans", "Belmopan"]},
    "Benin": {"iso3": "BEN", "terms": ["Benin", "Beninese", "Dahomey"]},
    "Bhutan": {"iso3": "BTN", "terms": ["Bhutan", "Bhutanese", "Thimphu"]},
    "Bolivia": {"iso3": "BOL", "terms": ["Bolivia", "Bolivian", "Bolivians"]},
    "Bosnia and Herzegovina": {"iso3": "BIH", "terms": ["Bosnia", "Bosnian", "Bosnians", "Herzegovina", "Sarajevo"]},
    "Botswana": {"iso3": "BWA", "terms": ["Botswana", "Botswanan", "Gaborone", "Bechuanaland"]},
    "Brazil": {"iso3": "BRA", "terms": ["Brazil", "Brazilian", "Brazilians", "Brasilia"]},
    "Brunei": {"iso3": "BRN", "terms": ["Brunei", "Bruneian"]},
    "Bulgaria": {"iso3": "BGR", "terms": ["Bulgaria", "Bulgarian", "Bulgarians", "Sofia"]},
    "Burkina Faso": {"iso3": "BFA", "terms": ["Burkinabe", "Ouagadougou"]},
    "Burundi": {"iso3": "BDI", "terms": ["Burundi", "Burundian", "Burundians", "Bujumbura", "Gitega"]},
    "Cabo Verde": {"iso3": "CPV", "terms": ["Praia"]},
    "Cambodia": {"iso3": "KHM", "terms": ["Cambodia", "Cambodian", "Cambodians", "Kampuchea", "Khmer"]},
    "Cameroon": {"iso3": "CMR", "terms": ["Cameroon", "Cameroonian", "Cameroonians", "Yaounde"]},
    "Canada": {"iso3": "CAN", "terms": ["Canada", "Canadian", "Canadians", "Ottawa", "Toronto", "Montreal", "Vancouver"]},
    "Central African Republic": {"iso3": "CAF", "terms": ["Bangui"]},
    "Chad": {"iso3": "TCD", "terms": ["Chad", "Chadian", "Chadians"]},
    "Chile": {"iso3": "CHL", "terms": ["Chile", "Chilean", "Chileans", "Santiago"]},
    "China": {"iso3": "CHN", "terms": ["China", "Chinese", "Beijing", "Peking", "Shanghai", "PRC"]},
    "Colombia": {"iso3": "COL", "terms": ["Colombia", "Colombian", "Colombians", "Bogota"]},
    "Comoros": {"iso3": "COM", "terms": ["Comoros", "Comorian", "Comorians", "Moroni"]},
    "Congo (DRC)": {"iso3": "COD", "terms": ["Kinshasa", "Zaire", "Leopoldville", "DRC", "DROC"]},
    "Congo (Republic)": {"iso3": "COG", "terms": ["Brazzaville", "Congo", "Congolese"]},
    "Costa Rica": {"iso3": "CRI", "terms": []},
    "Croatia": {"iso3": "HRV", "terms": ["Croatia", "Croatian", "Croatians", "Zagreb"]},
    "Cuba": {"iso3": "CUB", "terms": ["Cuba", "Cuban", "Cubans", "Havana"]},
    "Cyprus": {"iso3": "CYP", "terms": ["Cyprus", "Cypriot", "Cypriots", "Nicosia"]},
    "Czech Republic": {"iso3": "CZE", "terms": ["Czech", "Czechs", "Czechoslovakia", "Czechoslovak", "Czechoslovakian", "Prague", "Bohemia", "Czechia"]},
    "Denmark": {"iso3": "DNK", "terms": ["Denmark", "Danish", "Danes", "Copenhagen"]},
    "Djibouti": {"iso3": "DJI", "terms": ["Djibouti", "Djiboutian", "Djiboutians"]},
    "Dominica": {"iso3": "DMA", "terms": ["Dominica"]},
    "Dominican Republic": {"iso3": "DOM", "terms": []},
    "East Timor": {"iso3": "TLS", "terms": ["Timorese", "Dili"]},
    "Ecuador": {"iso3": "ECU", "terms": ["Ecuador", "Ecuadorian", "Ecuadorians", "Quito"]},
    "Egypt": {"iso3": "EGY", "terms": ["Egypt", "Egyptian", "Egyptians", "Cairo"]},
    "El Salvador": {"iso3": "SLV", "terms": ["Salvadoran", "Salvadorans"]},
    "Equatorial Guinea": {"iso3": "GNQ", "terms": ["Equatoguinean", "Malabo"]},
    "Eritrea": {"iso3": "ERI", "terms": ["Eritrea", "Eritrean", "Eritreans", "Asmara"]},
    "Estonia": {"iso3": "EST", "terms": ["Estonia", "Estonian", "Estonians", "Tallinn"]},
    "Eswatini": {"iso3": "SWZ", "terms": ["Eswatini", "Swaziland", "Swazi", "Swazis", "Mbabane"]},
    "Ethiopia": {"iso3": "ETH", "terms": ["Ethiopia", "Ethiopian", "Ethiopians", "Abyssinia", "Abyssinian"]},
    "Fiji": {"iso3": "FJI", "terms": ["Fiji", "Fijian", "Fijians", "Suva"]},
    "Finland": {"iso3": "FIN", "terms": ["Finland", "Finnish", "Finns", "Helsinki"]},
    "France": {"iso3": "FRA", "terms": ["France", "French", "Paris", "Marseille", "Lyon", "Gaul"]},
    "Gabon": {"iso3": "GAB", "terms": ["Gabon", "Gabonese", "Libreville"]},
    "Gambia": {"iso3": "GMB", "terms": ["Gambia", "Gambian", "Gambians", "Banjul"]},
    "Georgia": {"iso3": "GEO", "terms": ["Georgia", "Georgian", "Georgians", "Tbilisi"]},
    "Germany": {"iso3": "DEU", "terms": ["Germany", "German", "Germans", "Berlin", "Bonn", "Munich", "Hamburg", "Frankfurt", "FRG", "GDR"]},
    "Ghana": {"iso3": "GHA", "terms": ["Ghana", "Ghanaian", "Ghanaians", "Accra"]},
    "Greece": {"iso3": "GRC", "terms": ["Greece", "Greek", "Greeks", "Athens", "Hellenic", "Hellas"]},
    "Grenada": {"iso3": "GRD", "terms": ["Grenada", "Grenadian", "Grenadians"]},
    "Guatemala": {"iso3": "GTM", "terms": ["Guatemala", "Guatemalan", "Guatemalans"]},
    "Guinea": {"iso3": "GIN", "terms": ["Guinea", "Guinean", "Guineans", "Conakry"]},
    "Guinea-Bissau": {"iso3": "GNB", "terms": ["Bissau"]},
    "Guyana": {"iso3": "GUY", "terms": ["Guyana", "Guyanese", "Georgetown"]},
    "Haiti": {"iso3": "HTI", "terms": ["Haiti", "Haitian", "Haitians"]},
    "Honduras": {"iso3": "HND", "terms": ["Honduras", "Honduran", "Hondurans", "Tegucigalpa"]},
    "Hungary": {"iso3": "HUN", "terms": ["Hungary", "Hungarian", "Hungarians", "Budapest"]},
    "Iceland": {"iso3": "ISL", "terms": ["Iceland", "Icelandic", "Icelanders", "Reykjavik"]},
    "India": {"iso3": "IND", "terms": ["India", "Indian", "Indians", "Delhi", "Mumbai", "Bombay", "Calcutta", "Kolkata", "Chennai", "Madras", "Bangalore", "Bengaluru", "Hyderabad"]},
    "Indonesia": {"iso3": "IDN", "terms": ["Indonesia", "Indonesian", "Indonesians", "Jakarta", "Djakarta"]},
    "Iran": {"iso3": "IRN", "terms": ["Iran", "Iranian", "Iranians", "Tehran", "Persia", "Persian", "Persians"]},
    "Iraq": {"iso3": "IRQ", "terms": ["Iraq", "Iraqi", "Iraqis", "Baghdad", "Mesopotamia"]},
    "Ireland": {"iso3": "IRL", "terms": ["Ireland", "Irish", "Dublin", "Eire"]},
    "Israel": {"iso3": "ISR", "terms": ["Israel", "Israeli", "Israelis", "Jerusalem"]},
    "Italy": {"iso3": "ITA", "terms": ["Italy", "Italian", "Italians", "Rome", "Milan"]},
    "Ivory Coast": {"iso3": "CIV", "terms": ["Ivorian", "Ivorians", "Abidjan", "Yamoussoukro"]},
    "Jamaica": {"iso3": "JAM", "terms": ["Jamaica", "Jamaican", "Jamaicans", "Kingston"]},
    "Japan": {"iso3": "JPN", "terms": ["Japan", "Japanese", "Tokyo", "Osaka", "Hiroshima", "Nagasaki"]},
    "Jordan": {"iso3": "JOR", "terms": ["Jordan", "Jordanian", "Jordanians", "Amman"]},
    "Kazakhstan": {"iso3": "KAZ", "terms": ["Kazakhstan", "Kazakh", "Kazakhs", "Astana", "Almaty"]},
    "Kenya": {"iso3": "KEN", "terms": ["Kenya", "Kenyan", "Kenyans", "Nairobi"]},
    "Kiribati": {"iso3": "KIR", "terms": ["Kiribati", "Tarawa"]},
    "Kosovo": {"iso3": "XKX", "terms": ["Kosovo", "Kosovar", "Kosovars", "Pristina"]},
    "Kuwait": {"iso3": "KWT", "terms": ["Kuwait", "Kuwaiti", "Kuwaitis"]},
    "Kyrgyzstan": {"iso3": "KGZ", "terms": ["Kyrgyzstan", "Kyrgyz", "Bishkek"]},
    "Laos": {"iso3": "LAO", "terms": ["Laos", "Lao", "Laotian", "Laotians", "Vientiane"]},
    "Latvia": {"iso3": "LVA", "terms": ["Latvia", "Latvian", "Latvians", "Riga"]},
    "Lebanon": {"iso3": "LBN", "terms": ["Lebanon", "Lebanese", "Beirut"]},
    "Lesotho": {"iso3": "LSO", "terms": ["Lesotho", "Basotho", "Maseru"]},
    "Liberia": {"iso3": "LBR", "terms": ["Liberia", "Liberian", "Liberians", "Monrovia"]},
    "Libya": {"iso3": "LBY", "terms": ["Libya", "Libyan", "Libyans", "Tripoli", "Benghazi"]},
    "Liechtenstein": {"iso3": "LIE", "terms": ["Liechtenstein", "Vaduz"]},
    "Lithuania": {"iso3": "LTU", "terms": ["Lithuania", "Lithuanian", "Lithuanians", "Vilnius"]},
    "Luxembourg": {"iso3": "LUX", "terms": ["Luxembourg", "Luxembourgish", "Luxembourger"]},
    "Madagascar": {"iso3": "MDG", "terms": ["Madagascar", "Malagasy", "Antananarivo"]},
    "Malawi": {"iso3": "MWI", "terms": ["Malawi", "Malawian", "Malawians", "Lilongwe", "Nyasaland"]},
    "Malaysia": {"iso3": "MYS", "terms": ["Malaysia", "Malaysian", "Malaysians", "Malaya", "Malayan"]},
    "Maldives": {"iso3": "MDV", "terms": ["Maldives", "Maldivian", "Maldivians"]},
    "Mali": {"iso3": "MLI", "terms": ["Mali", "Malian", "Malians", "Bamako"]},
    "Malta": {"iso3": "MLT", "terms": ["Malta", "Maltese", "Valletta"]},
    "Mauritania": {"iso3": "MRT", "terms": ["Mauritania", "Mauritanian", "Mauritanians", "Nouakchott"]},
    "Mauritius": {"iso3": "MUS", "terms": ["Mauritius", "Mauritian", "Mauritians"]},
    "Mexico": {"iso3": "MEX", "terms": ["Mexico", "Mexican", "Mexicans"]},
    "Micronesia": {"iso3": "FSM", "terms": ["Micronesia", "Micronesian", "Palikir"]},
    "Moldova": {"iso3": "MDA", "terms": ["Moldova", "Moldovan", "Moldovans", "Chisinau", "Bessarabia", "Moldavia"]},
    "Monaco": {"iso3": "MCO", "terms": ["Monaco", "Monegasque"]},
    "Mongolia": {"iso3": "MNG", "terms": ["Mongolia", "Mongolian", "Mongolians", "Ulaanbaatar"]},
    "Montenegro": {"iso3": "MNE", "terms": ["Montenegro", "Montenegrin", "Montenegrins", "Podgorica"]},
    "Morocco": {"iso3": "MAR", "terms": ["Morocco", "Moroccan", "Moroccans", "Rabat", "Casablanca"]},
    "Mozambique": {"iso3": "MOZ", "terms": ["Mozambique", "Mozambican", "Mozambicans", "Maputo"]},
    "Myanmar": {"iso3": "MMR", "terms": ["Myanmar", "Burma", "Burmese", "Naypyidaw", "Rangoon", "Yangon"]},
    "Namibia": {"iso3": "NAM", "terms": ["Namibia", "Namibian", "Namibians", "Windhoek"]},
    "Nauru": {"iso3": "NRU", "terms": ["Nauru", "Nauruan"]},
    "Nepal": {"iso3": "NPL", "terms": ["Nepal", "Nepalese", "Nepali", "Nepalis", "Kathmandu"]},
    "Netherlands": {"iso3": "NLD", "terms": ["Netherlands", "Dutch", "Amsterdam", "Holland"]},
    "New Zealand": {"iso3": "NZL", "terms": ["Wellington", "Auckland"]},
    "Nicaragua": {"iso3": "NIC", "terms": ["Nicaragua", "Nicaraguan", "Nicaraguans", "Managua"]},
    "Niger": {"iso3": "NER", "terms": ["Niger", "Nigerien", "Nigeriens", "Niamey"]},
    "Nigeria": {"iso3": "NGA", "terms": ["Nigeria", "Nigerian", "Nigerians", "Abuja", "Lagos"]},
    "North Korea": {"iso3": "PRK", "terms": ["Pyongyang", "DPRK"]},
    "North Macedonia": {"iso3": "MKD", "terms": ["Macedonia", "Macedonian", "Macedonians", "Skopje", "FYROM"]},
    "Norway": {"iso3": "NOR", "terms": ["Norway", "Norwegian", "Norwegians", "Oslo"]},
    "Oman": {"iso3": "OMN", "terms": ["Oman", "Omani", "Omanis", "Muscat"]},
    "Pakistan": {"iso3": "PAK", "terms": ["Pakistan", "Pakistani", "Pakistanis", "Islamabad", "Karachi", "Lahore", "Rawalpindi", "Peshawar"]},
    "Palau": {"iso3": "PLW", "terms": ["Palau", "Palauan", "Palauans"]},
    "Palestine": {"iso3": "PSE", "terms": ["Palestine", "Palestinian", "Palestinians", "Ramallah", "Gaza"]},
    "Panama": {"iso3": "PAN", "terms": ["Panama", "Panamanian", "Panamanians"]},
    "Papua New Guinea": {"iso3": "PNG", "terms": []},
    "Paraguay": {"iso3": "PRY", "terms": ["Paraguay", "Paraguayan", "Paraguayans", "Asuncion"]},
    "Peru": {"iso3": "PER", "terms": ["Peru", "Peruvian", "Peruvians", "Lima"]},
    "Philippines": {"iso3": "PHL", "terms": ["Philippines", "Philippine", "Filipino", "Filipinos", "Manila"]},
    "Poland": {"iso3": "POL", "terms": ["Poland", "Polish", "Poles", "Warsaw"]},
    "Portugal": {"iso3": "PRT", "terms": ["Portugal", "Portuguese", "Lisbon", "Goa"]},
    "Qatar": {"iso3": "QAT", "terms": ["Qatar", "Qatari", "Qataris", "Doha"]},
    "Romania": {"iso3": "ROU", "terms": ["Romania", "Romanian", "Romanians", "Bucharest", "Rumania", "Rumanian"]},
    "Russia": {"iso3": "RUS", "terms": ["Russia", "Russian", "Russians", "Moscow", "Soviet", "Soviets", "USSR", "Kremlin", "Leningrad", "Stalingrad"]},
    "Rwanda": {"iso3": "RWA", "terms": ["Rwanda", "Rwandan", "Rwandans", "Kigali"]},
    "Samoa": {"iso3": "WSM", "terms": ["Samoa", "Samoan", "Samoans", "Apia"]},
    "Saudi Arabia": {"iso3": "SAU", "terms": ["Saudi", "Saudis", "Riyadh", "Jeddah", "Mecca", "Medina"]},
    "Senegal": {"iso3": "SEN", "terms": ["Senegal", "Senegalese", "Dakar"]},
    "Serbia": {"iso3": "SRB", "terms": ["Serbia", "Serbian", "Serbians", "Belgrade", "Yugoslavia", "Yugoslav", "Yugoslavs", "Yugoslavian"]},
    "Seychelles": {"iso3": "SYC", "terms": ["Seychelles", "Seychellois"]},
    "Sierra Leone": {"iso3": "SLE", "terms": ["Freetown"]},
    "Singapore": {"iso3": "SGP", "terms": ["Singapore", "Singaporean", "Singaporeans"]},
    "Slovakia": {"iso3": "SVK", "terms": ["Slovakia", "Slovak", "Slovaks", "Bratislava"]},
    "Slovenia": {"iso3": "SVN", "terms": ["Slovenia", "Slovenian", "Slovenians", "Ljubljana"]},
    "Solomon Islands": {"iso3": "SLB", "terms": ["Honiara"]},
    "Somalia": {"iso3": "SOM", "terms": ["Somalia", "Somali", "Somalis", "Mogadishu"]},
    "South Africa": {"iso3": "ZAF", "terms": ["Pretoria", "Johannesburg"]},
    "South Korea": {"iso3": "KOR", "terms": ["Seoul"]},
    "South Sudan": {"iso3": "SSD", "terms": ["Juba"]},
    "Spain": {"iso3": "ESP", "terms": ["Spain", "Spanish", "Spaniards", "Madrid", "Barcelona"]},
    "Sri Lanka": {"iso3": "LKA", "terms": ["Colombo", "Ceylon", "Ceylonese"]},
    "Sudan": {"iso3": "SDN", "terms": ["Sudan", "Sudanese", "Khartoum"]},
    "Suriname": {"iso3": "SUR", "terms": ["Suriname", "Surinamese", "Paramaribo"]},
    "Sweden": {"iso3": "SWE", "terms": ["Sweden", "Swedish", "Swedes", "Stockholm"]},
    "Switzerland": {"iso3": "CHE", "terms": ["Switzerland", "Swiss", "Bern", "Geneva", "Zurich"]},
    "Syria": {"iso3": "SYR", "terms": ["Syria", "Syrian", "Syrians", "Damascus"]},
    "Taiwan": {"iso3": "TWN", "terms": ["Taiwan", "Taiwanese", "Taipei", "Formosa"]},
    "Tajikistan": {"iso3": "TJK", "terms": ["Tajikistan", "Tajik", "Tajiks", "Dushanbe"]},
    "Tanzania": {"iso3": "TZA", "terms": ["Tanzania", "Tanzanian", "Tanzanians", "Dodoma", "Tanganyika", "Zanzibar"]},
    "Thailand": {"iso3": "THA", "terms": ["Thailand", "Thai", "Thais", "Bangkok", "Siam", "Siamese"]},
    "Togo": {"iso3": "TGO", "terms": ["Togo", "Togolese", "Lome"]},
    "Tonga": {"iso3": "TON", "terms": ["Tonga", "Tongan", "Tongans"]},
    "Trinidad and Tobago": {"iso3": "TTO", "terms": ["Trinidad", "Tobago", "Trinidadian"]},
    "Tunisia": {"iso3": "TUN", "terms": ["Tunisia", "Tunisian", "Tunisians", "Tunis"]},
    "Turkey": {"iso3": "TUR", "terms": ["Turkey", "Turkish", "Turks", "Ankara", "Istanbul", "Constantinople", "Ottoman", "Turkiye"]},
    "Turkmenistan": {"iso3": "TKM", "terms": ["Turkmenistan", "Turkmen", "Turkmens", "Ashgabat"]},
    "Tuvalu": {"iso3": "TUV", "terms": ["Tuvalu", "Tuvaluan", "Funafuti"]},
    "Uganda": {"iso3": "UGA", "terms": ["Uganda", "Ugandan", "Ugandans", "Kampala"]},
    "Ukraine": {"iso3": "UKR", "terms": ["Ukraine", "Ukrainian", "Ukrainians", "Kyiv", "Kiev"]},
    "United Arab Emirates": {"iso3": "ARE", "terms": ["UAE", "Emirati", "Emiratis", "Dubai"]},
    "United Kingdom": {"iso3": "GBR", "terms": ["Britain", "British", "Britons", "London", "England", "English", "Scotland", "Scottish", "Wales", "Welsh"]},
    "United States": {"iso3": "USA", "terms": ["American", "Americans"]},
    "Uruguay": {"iso3": "URY", "terms": ["Uruguay", "Uruguayan", "Uruguayans", "Montevideo"]},
    "Uzbekistan": {"iso3": "UZB", "terms": ["Uzbekistan", "Uzbek", "Uzbeks", "Tashkent"]},
    "Vanuatu": {"iso3": "VUT", "terms": ["Vanuatu"]},
    "Vatican City": {"iso3": "VAT", "terms": ["Vatican"]},
    "Venezuela": {"iso3": "VEN", "terms": ["Venezuela", "Venezuelan", "Venezuelans", "Caracas"]},
    "Vietnam": {"iso3": "VNM", "terms": ["Vietnam", "Vietnamese", "Hanoi", "Saigon"]},
    "Yemen": {"iso3": "YEM", "terms": ["Yemen", "Yemeni", "Yemenis", "Sanaa", "Aden"]},
    "Zambia": {"iso3": "ZMB", "terms": ["Zambia", "Zambian", "Zambians", "Lusaka"]},
    "Zimbabwe": {"iso3": "ZWE", "terms": ["Zimbabwe", "Zimbabwean", "Zimbabweans", "Harare", "Rhodesia", "Rhodesian"]},
    # --- Additions from countrycode R package (Arel-Bundock et al. 2018) ---
    "Hong Kong": {"iso3": "HKG", "terms": []},
    "Macao": {"iso3": "MAC", "terms": ["Macao", "Macau"]},
    "Falkland Islands": {"iso3": "FLK", "terms": ["Falkland", "Falklands", "Malvinas"]},
    "Western Sahara": {"iso3": "ESH", "terms": ["Sahrawi"]},
    "Curacao": {"iso3": "CUW", "terms": ["Curacao"]},
    "Puerto Rico": {"iso3": "PRI", "terms": []},
    "Guam": {"iso3": "GUM", "terms": ["Guam", "Guamanian"]},
    "Tibet": {"iso3": "XTB", "terms": ["Tibet", "Tibetan", "Tibetans"]},
    "Greenland": {"iso3": "GRL", "terms": ["Greenland"]},
    "Gibraltar": {"iso3": "GIB", "terms": ["Gibraltar"]},
    "Bermuda": {"iso3": "BMU", "terms": ["Bermuda", "Bermudian"]},
    "Cayman Islands": {"iso3": "CYM", "terms": ["Cayman"]},
}

# Multi-word terms that need regex (can't be caught by single-word lookup)
MULTI_WORD_TERMS = [
    ("Bangladesh", "BGD", "East Pakistan"),
    ("Burkina Faso", "BFA", "Burkina Faso"),
    ("Cabo Verde", "CPV", "Cabo Verde"),
    ("Cabo Verde", "CPV", "Cape Verde"),
    ("Cabo Verde", "CPV", "Cape Verdean"),
    ("Cambodia", "KHM", "Phnom Penh"),
    ("Central African Republic", "CAF", "Central African Republic"),
    ("Central African Republic", "CAF", "Central African"),
    ("China", "CHN", "People's Republic of China"),
    ("China", "CHN", "Peoples Republic of China"),
    ("Congo (DRC)", "COD", "Democratic Republic of the Congo"),
    ("Congo (DRC)", "COD", "Democratic Republic of Congo"),
    ("Congo (DRC)", "COD", "Belgian Congo"),
    ("Congo (Republic)", "COG", "Republic of the Congo"),
    ("Congo (Republic)", "COG", "Republic of Congo"),
    ("Costa Rica", "CRI", "Costa Rica"),
    ("Costa Rica", "CRI", "Costa Rican"),
    ("Costa Rica", "CRI", "Costa Ricans"),
    ("Dominican Republic", "DOM", "Dominican Republic"),
    ("Dominican Republic", "DOM", "Santo Domingo"),
    ("East Timor", "TLS", "East Timor"),
    ("East Timor", "TLS", "Timor-Leste"),
    ("Egypt", "EGY", "United Arab Republic"),
    ("El Salvador", "SLV", "El Salvador"),
    ("El Salvador", "SLV", "San Salvador"),
    ("Equatorial Guinea", "GNQ", "Equatorial Guinea"),
    ("Ethiopia", "ETH", "Addis Ababa"),
    ("Germany", "DEU", "West Germany"),
    ("Germany", "DEU", "East Germany"),
    ("Germany", "DEU", "Federal Republic of Germany"),
    ("Germany", "DEU", "German Democratic Republic"),
    ("Ghana", "GHA", "Gold Coast"),
    ("India", "IND", "New Delhi"),
    ("Israel", "ISR", "Tel Aviv"),
    ("Ivory Coast", "CIV", "Ivory Coast"),
    ("Ivory Coast", "CIV", "Cote d'Ivoire"),
    ("Malaysia", "MYS", "Kuala Lumpur"),
    ("Namibia", "NAM", "South West Africa"),
    ("Namibia", "NAM", "South-West Africa"),
    ("Netherlands", "NLD", "The Hague"),
    ("New Zealand", "NZL", "New Zealand"),
    ("New Zealand", "NZL", "New Zealander"),
    ("New Zealand", "NZL", "New Zealanders"),
    ("North Korea", "PRK", "North Korea"),
    ("North Korea", "PRK", "North Korean"),
    ("North Korea", "PRK", "North Koreans"),
    ("North Macedonia", "MKD", "North Macedonia"),
    ("Papua New Guinea", "PNG", "Papua New Guinea"),
    ("Papua New Guinea", "PNG", "Papua New Guinean"),
    ("Argentina", "ARG", "Buenos Aires"),
    ("Brazil", "BRA", "Rio de Janeiro"),
    ("Brazil", "BRA", "Sao Paulo"),
    ("Brunei", "BRN", "Bandar Seri Begawan"),
    ("Haiti", "HTI", "Port-au-Prince"),
    ("Marshall Islands", "MHL", "Marshall Islands"),
    ("Mexico", "MEX", "Mexico City"),
    ("Mauritius", "MUS", "Port Louis"),
    ("Russia", "RUS", "Soviet Union"),
    ("Russia", "RUS", "St. Petersburg"),
    ("Saudi Arabia", "SAU", "Saudi Arabia"),
    ("Sierra Leone", "SLE", "Sierra Leone"),
    ("Sierra Leone", "SLE", "Sierra Leonean"),
    ("Solomon Islands", "SLB", "Solomon Islands"),
    ("South Africa", "ZAF", "South Africa"),
    ("South Africa", "ZAF", "South African"),
    ("South Africa", "ZAF", "South Africans"),
    ("South Africa", "ZAF", "Cape Town"),
    ("South Korea", "KOR", "South Korea"),
    ("South Korea", "KOR", "South Korean"),
    ("South Korea", "KOR", "South Koreans"),
    ("South Korea", "KOR", "Republic of Korea"),
    ("South Sudan", "SSD", "South Sudan"),
    ("South Sudan", "SSD", "South Sudanese"),
    ("Sri Lanka", "LKA", "Sri Lanka"),
    ("Sri Lanka", "LKA", "Sri Lankan"),
    ("Sri Lanka", "LKA", "Sri Lankans"),
    ("Tanzania", "TZA", "Dar es Salaam"),
    ("Trinidad and Tobago", "TTO", "Port of Spain"),
    ("United Arab Emirates", "ARE", "United Arab Emirates"),
    ("United Arab Emirates", "ARE", "Abu Dhabi"),
    ("United Kingdom", "GBR", "United Kingdom"),
    ("United Kingdom", "GBR", "Great Britain"),
    ("United States", "USA", "United States"),
    ("United States", "USA", "Washington D.C."),
    ("United States", "USA", "Washington DC"),
    ("United States", "USA", "New York"),
    ("Vietnam", "VNM", "Viet Nam"),
    ("Vietnam", "VNM", "Ho Chi Minh City"),
    ("Vietnam", "VNM", "North Vietnam"),
    ("Vietnam", "VNM", "South Vietnam"),
    ("Yemen", "YEM", "South Yemen"),
    ("Yemen", "YEM", "North Yemen"),
    ("Zambia", "ZMB", "Northern Rhodesia"),
    ("Zimbabwe", "ZWE", "Southern Rhodesia"),
    ("Namibia", "NAM", "South West Africa"),
    ("Samoa", "WSM", "Western Samoa"),
    ("Vanuatu", "VUT", "New Hebrides"),
    ("Vanuatu", "VUT", "Port Vila"),
    ("Saint Kitts and Nevis", "KNA", "Saint Kitts"),
    ("Saint Kitts and Nevis", "KNA", "St. Kitts"),
    ("Saint Lucia", "LCA", "Saint Lucia"),
    ("Saint Lucia", "LCA", "St. Lucia"),
    ("Saint Vincent and the Grenadines", "VCT", "Saint Vincent"),
    ("Saint Vincent and the Grenadines", "VCT", "St. Vincent"),
    ("San Marino", "SMR", "San Marino"),
    ("Sao Tome and Principe", "STP", "Sao Tome"),
    ("Mazar-i-Sharif", "AFG", "Mazar-i-Sharif"),
    ("Vatican City", "VAT", "Holy See"),
    ("Tuvalu", "TUV", "Tuvalu"),
    # --- Additions from countrycode R package (Arel-Bundock et al. 2018) ---
    ("Congo (DRC)", "COD", "Belgian Congo"),
    ("Congo (DRC)", "COD", "Congo Free State"),
    ("Congo (Republic)", "COG", "Congo-Brazzaville"),
    ("Burkina Faso", "BFA", "Upper Volta"),
    ("Ghana", "GHA", "Gold Coast"),
    ("Kenya", "KEN", "British East Africa"),
    ("Serbia", "SRB", "Serbia and Montenegro"),
    ("Hong Kong", "HKG", "Hong Kong"),
    ("Falkland Islands", "FLK", "Falkland Islands"),
    ("Western Sahara", "ESH", "Western Sahara"),
    ("Puerto Rico", "PRI", "Puerto Rico"),
    ("Puerto Rico", "PRI", "Puerto Rican"),
    ("Cayman Islands", "CYM", "Cayman Islands"),
]

# ============================================================
# Build lookup structures
# ============================================================

print("Building lookup structures...")

# Single-word dict: lowered term -> (country, iso3)
single_word_lookup = {}
for country, info in COUNTRIES.items():
    for term in info["terms"]:
        if ' ' not in term and '-' not in term and "'" not in term:
            key = term.lower()
            if key not in single_word_lookup:
                single_word_lookup[key] = (country, info["iso3"])

# Multi-word: build one combined regex sorted by length desc
mw_terms_sorted = sorted(MULTI_WORD_TERMS, key=lambda x: len(x[2]), reverse=True)
mw_escaped = []
mw_map = {}
for country, iso3, term in mw_terms_sorted:
    esc = re.escape(term)
    key = term.lower()
    if key not in mw_map:
        mw_map[key] = (country, iso3)
        mw_escaped.append(esc)

MW_PATTERN = re.compile(r'\b(?:' + '|'.join(mw_escaped) + r')\b', re.IGNORECASE) if mw_escaped else None

# Word tokenizer
WORD_RE = re.compile(r"[A-Za-z]+(?:'[A-Za-z]+)?")

# India self-reference
INDIA_SELF_REF = re.compile(
    r'\b('
    r'we|our|ours|us'
    r'|our\s+country|our\s+nation|our\s+land|our\s+people|our\s+republic'
    r'|our\s+government|our\s+state|our\s+soil'
    r'|this\s+country|this\s+nation|this\s+land|this\s+republic'
    r'|the\s+nation|the\s+country|the\s+republic'
    r'|Bharat|Bharati|Bharatiya|Bharatiyata'
    r'|Hindustan|Hindustani|Hindusthan'
    r')\b',
    re.IGNORECASE
)

# Sentence splitting
SENT_SPLIT = re.compile(
    r'(?<=[.!?])\s+'
    r'|(?<=[.!?])(?=[A-Z"])'
    r'|\n{2,}'
)

def split_sentences(text):
    text = re.sub(r'\s+', ' ', text).strip()
    raw = SENT_SPLIT.split(text)
    return [s.strip() for s in raw if len(s.strip()) >= 10]

def detect_countries(sentence):
    found = {}
    # 1. Single-word lookup (fast)
    for word in WORD_RE.findall(sentence):
        key = word.lower()
        if key in single_word_lookup:
            cname, iso3 = single_word_lookup[key]
            if iso3 not in found:
                found[iso3] = cname
    # 2. Multi-word regex (one pass)
    if MW_PATTERN:
        for m in MW_PATTERN.finditer(sentence):
            key = m.group(0).lower()
            if key in mw_map:
                cname, iso3 = mw_map[key]
                if iso3 not in found:
                    found[iso3] = cname
    return [(name, iso3) for iso3, name in found.items()]

def has_india_self_reference(sentence):
    return bool(INDIA_SELF_REF.search(sentence))

# ============================================================
# Main
# ============================================================

def main():
    print("Loading source data...")
    with open(INPUT, 'r') as f:
        records = json.load(f)

    records = [r for r in records if r.get('office') != 'President']
    print(f"Non-President records: {len(records)}")

    total_sentences = 0
    total_with_countries = 0
    total_india_self_ref = 0
    doc_count = 0
    start = time.time()

    with open(OUTPUT, 'w') as out:
        out.write('[\n')
        first = True

        for i, rec in enumerate(records):
            doc_id = rec['doc_id']
            title = rec.get('title', '')
            date = rec.get('date', '')
            source = rec.get('source', '')
            text = rec.get('text', '')

            sentences = split_sentences(text)
            doc_count += 1

            for sid, sent in enumerate(sentences, 1):
                countries = detect_countries(sent)
                country_names = [c[0] for c in countries]
                iso3_codes = [c[1] for c in countries]

                india_already = 'IND' in iso3_codes
                has_self_ref = has_india_self_reference(sent)

                if has_self_ref and not india_already:
                    country_names.append("India")
                    iso3_codes.append("IND")
                    total_india_self_ref += 1

                if country_names:
                    total_with_countries += 1

                row = {
                    "doc_id": doc_id,
                    "title": title,
                    "date": date,
                    "source": source,
                    "sentence_id": f"{doc_id}_s{sid}",
                    "sentence_text": sent,
                    "countries_mentioned": country_names,
                    "iso3_codes": iso3_codes,
                }

                if not first:
                    out.write(',\n')
                json.dump(row, out, ensure_ascii=False)
                first = False
                total_sentences += 1

            if (i + 1) % 5000 == 0:
                elapsed = time.time() - start
                pct = (i + 1) / len(records) * 100
                rate = total_sentences / elapsed
                print(f"  {i+1}/{len(records)} ({pct:.0f}%) | {total_sentences:,} sents | {rate:.0f} sent/s | {elapsed:.0f}s")

        out.write('\n]\n')

    elapsed = time.time() - start
    print(f"\nDone in {elapsed:.1f}s")
    print(f"Documents: {doc_count:,}")
    print(f"Sentences: {total_sentences:,}")
    print(f"With country mentions: {total_with_countries:,}")
    print(f"India self-refs added: {total_india_self_ref:,}")
    print(f"Output: {OUTPUT}")
    print(f"Size: {os.path.getsize(OUTPUT) / (1024*1024):.1f} MB")

if __name__ == "__main__":
    main()
