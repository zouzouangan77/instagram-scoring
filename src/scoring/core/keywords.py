# app/core/keywords2.py
"""
Module contenant tous les mots-clés et patterns pour la détection religieuse
Séparé pour faciliter la maintenance et les tests
"""

import re
from typing import List, Dict, Pattern, Set


class ReligiousKeywords:
    """Classe contenant tous les mots-clés religieux"""
    
    # === MOTS-CLÉS CORE FRANÇAIS ===
    CORE_FRENCH = [
        'dieu', 'jésus', 'jesus', 'christ', 'seigneur', 'lord',
        'bible', 'écriture', 'scripture', 'évangile', 'gospel',
        'prière', 'prayer', 'prier', 'pray', 'foi', 'faith', 'croire', 'believe',
        'église', 'church', 'culte', 'worship', 'adoration', 'louange', 'praise',
        'amen', 'alleluia', 'hallelujah', 'hosanna', 'golgotha'
    ]
    
    # === HIÉRARCHIE RELIGIEUSE ===
    RELIGIOUS_HIERARCHY = [
        'diacre', 'deacon', 'évêque', 'bishop', 'archevêque', 'archbishop',
        'pape', 'pope', 'prêtre', 'priest', 'curé', 'parish priest',
        'pasteur', 'pastor', 'ministre', 'minister', 'prédicateur', 'preacher',
        'missionnaire', 'missionary', 'évangéliste', 'evangelist',
        'ancien', 'elder', 'patriarche', 'patriarch', 'clerc', 'cleric'
    ]
    
    # === CONCEPTS RELIGIEUX ===
    CONCEPTS = [
        'salut', 'salvation', 'grâce', 'grace', 'pardon', 'forgiveness',
        'rédemption', 'redemption', 'rédempteur', 'redeemer',
        'résurrection', 'resurrection', 'crucifixion', 'crucifix',
        'incarnation', 'trinité', 'trinity',
        'saint', 'sainte', 'holy', 'esprit', 'spirit', 'saint-esprit', 'holy spirit',
        'divin', 'divine', 'divinité', 'divinity',
        'béni', 'blessed', 'bénédiction', 'blessing', 'béatitude', 'beatitude',
        'miracle', 'témoignage', 'testimony', 'témoin', 'witness',
        'gratitude', 'reconnaissance', 'mariage', 'marriage', 'disciples', 'disciple',
        'création', 'creation', 'révélation', 'revelation', 'volonté de dieu', 'will of god',
        'volonté divine', 'divine will', 'providence', 'mystère', 'mystery',
        'prophétie', 'prophecy', 'immaculée conception', 'immaculate conception',
        'immortalité', 'immortality', 'infaillibilité', 'infallibility',
        'justification', 'sanctification', 'régénération', 'regeneration',
        'expiation', 'atonement', 'rémission des péchés', 'remission of sins'
    ]
    
    # === ÉMOTIONS/VALEURS CHRÉTIENNES ===
    VALUES = [
        'amour', 'love', 'paix', 'peace', 'joie', 'joy', 
        'espoir', 'hope', 'espérance', 'espérance chrétienne', 'christian hope',
        'lumière', 'light', 'justice', 'righteousness',
        'charité', 'charity', 'humilité', 'humility',
        'miséricorde', 'mercy', 'miséricordieux', 'merciful',
        'bonté', 'goodness', 'confiance', 'trust', 'ferveur', 'fervor',
        'piété', 'piety', 'dévotion', 'devotion', 'bienfaisance', 'beneficence',
        'vertu', 'virtue', 'fête', 'passion'
    ]
    
    # === LIEUX/CONCEPTS ÉTERNELS ===
    ETERNAL_CONCEPTS = [
        'paradis', 'heaven', 'ciel', 'enfer', 'hell', 'purgatoire', 'purgatory',
        'éternel', 'eternal', 'éternité', 'eternity', 'royaume', 'kingdom',
        'royaume de dieu', 'kingdom of god', 'royaume des cieux',
        'community', 'jugement dernier', 'last judgment', 'nativité', 'nativity'
    ]
    
    # === PERSONNES RELIGIEUSES ===
    RELIGIOUS_PERSONS = [
        'chrétien', 'chrétienne', 'christian', 'chrétienté', 'christendom',
        'christianisme', 'christianity',
        'catholique', 'catholic', 'protestant', 'évangélique', 'evangelical',
        'orthodoxe', 'orthodox', 'baptiste', 'baptist', 'méthodiste', 'methodist',
        'luthérien', 'lutheran', 'presbytérien', 'presbyterian',
        'pentecôtiste', 'pentecostal', 'capucin', 'capuchin',
        'frère', 'brother', 'sœur', 'sister', 'chaplain', 'moine', 'monk',
        'fidèle', 'faithful', 'croyant', 'believer', 'néophyte', 'neophyte',
        'converti', 'convert', 'conversion', 'pécheur', 'sinner',
        'sauveur', 'savior', 'messie', 'messiah', 'prophète', 'prophet',
        'apôtre', 'apostle', 'ange', 'angel'
    ]
    
    # === RITUELS/SACREMENTS ===
    RITUALS = [
        'baptême', 'baptism', 'eucharistie', 'eucharist', 'eucharistique', 'eucharistic',
        'communion', 'confirmation', 'confession', 'messe', 'mass',
        'fellowship', 'alliance', 'covenant', 'discipleship',
        'absolution', 'pénitence', 'penance', 'repentance',
        'ordination', 'consécration', 'consecration', 'chrismation',
        'canonisation', 'canonization', 'béatification', 'beatification',
        'vénération', 'veneration', 'adoration', 'intercession', 'invocation',
        'génuflexion', 'genuflection', 'procession', 'sacrifice',
        'oblation', 'purification', 'initiation', 'exultation'
    ]
    
    # === FÊTES LITURGIQUES ===
    LITURGICAL_FEASTS = [
        'noël', 'christmas', 'pâques', 'easter', 'ascension',
        'pentecôte', 'pentecost', 'toussaint', 'all saints\' day',
        'carême', 'lent', 'annonciation', 'annunciation',
        'assomption', 'assumption', 'transfiguration',
        'solennité', 'solemnity', 'jubilé', 'jubilee'
    ]
    
    # === LIEUX DE CULTE ===
    WORSHIP_PLACES = [
        'église', 'church', 'chapelle', 'chapel', 'cathédrale', 'cathedral',
        'monastère', 'monastery', 'abbaye', 'abbey', 'couvent', 'convent',
        'paroisse', 'parish', 'vatican', 'temple', 'tabernacle',
        'sépulcre', 'sepulchre'
    ]
    
    # === TERMES BIBLIQUES ===
    BIBLICAL_TERMS = [
        'péché', 'sin', 'prophète', 'prophet', 'apocalypse',
        'démon', 'demon', 'diable', 'devil', 'satan',
        'agneau de dieu', 'lamb of god', 'fils de dieu', 'son of god',
        'parole de dieu', 'word of god', 'maison de dieu', 'enfants de dieu',
        'corps du christ', 'épouse du christ', 'sang du christ',
        'roi des rois', 'king of kings', 'seigneur des seigneurs', 'lord of lords',
        'parabole', 'parable', 'épître', 'epistle', 'psaume', 'psalm',
        'exégèse', 'exegesis', 'doctrine', 'théologie', 'theology',
        'spiritualité', 'spirituality', 'spirituel', 'spiritual',
        'hérésie', 'heresy', 'hérétique', 'heretic'
    ]
    
    # === TITRES ET HONORIFIQUES ===
    RELIGIOUS_TITLES = [
        'sacré-cœur', 'sacred heart', 'vierge marie', 'virgin mary',
        'notre-dame', 'our lady', 'notre père', 'our father',
        'béni soit-il', 'blessed be he', 'gloire à dieu', 'glory to god',
        'paraclet', 'paraclete'
    ]
    
    # === OBJETS ET SYMBOLES LITURGIQUES ===
    LITURGICAL_OBJECTS = [
        'hostie', 'host', 'chapelet', 'rosary', 'crucifix',
        'cène', 'last supper', 'cantique', 'canticle',
        'crédo', 'creed', 'magnificat', 'agnus dei', 'ave maria',
        'commandement', 'commandment'
    ]
    
    # === TERMES ORGANISATIONNELS ===
    ORGANIZATIONAL = [
        'concile', 'council', 'synode', 'synod', 'curie', 'curia',
        'épiscopat', 'episcopate', 'catéchèse', 'catechesis',
        'évangélisation', 'evangelization', 'mission', 'missionnaire', 'missionary',
        'service', 'hommage', 'homage', 'quête', 'collection'
    ]
    
    # === TERMES LITURGIQUES DIVERS ===
    LITURGICAL_MISC = [
        'sermon', 'homélie', 'homily', 'sermon sur la montagne', 'sermon on the mount',
        'liturgie', 'liturgy', 'liturgique', 'liturgical', 'rite',
        'laudes', 'lauds', 'chœur', 'choir', 'célébration', 'celebration',
        'gloire', 'glory', 'bienheureux', 'ascèse', 'asceticism',
        'martyre', 'martyrdom', 'stigmatisation', 'stigmatization',
        'jouir de la présence de dieu', 'enjoy the presence of god',
        'communion des saints', 'communion of saints',
        'trésor de l\'église', 'treasury of the church',
        'épreuve', 'trial', 'vœu', 'vow', 'charisme', 'charisma',
        'estime', 'esteem', 'renaissance', 'sacerdotal', 'sacré', 'sacred',
        'sanctifié', 'sanctified', 'révélation divine', 'divine revelation',
        'prière de supplication', 'supplication prayer', 'méditation', 'meditation',
        'jeûne', 'fasting', 'religion', 'lourdes'
    ]
    
    # === EXPRESSIONS COMPLÈTES FRANÇAIS ===
    FRENCH_EXPRESSIONS = [
        'dieu est bon', 'loué soit dieu', 'dieu soit loué', 'gloire à dieu',
        'louer dieu', 'louer le seigneur', 'adorons le seigneur',
        'jésus sauve', 'jésus christ', 'au nom de jésus', 'viens esprit saint',
        'béni et reconnaissant', 'la foi avant la peur', 'dieu en premier',
        'faire confiance à dieu', 'avoir confiance en dieu',
        'marcher avec dieu', 'servir dieu', 'suivre le christ',
        'né de nouveau', 'sauvé par grâce',
        'dieu merci', 'dieu vous bénisse', 'que dieu vous bénisse',
        'dieu vous aime', 'que la paix soit avec vous', 'prier pour',
        'prions ensemble', 'notre père', 'je vous salue marie'
    ]
    
    # === EXPRESSIONS COMPLÈTES ANGLAIS ===
    ENGLISH_EXPRESSIONS = [
        'god is good', 'glory to god', 'praise the lord', 'jesus saves',
        'word of god', 'son of god', 'kingdom of god', 'god bless you',
        'praise god', 'our lord', 'holy spirit', 'blessed and grateful',
        'faith over fear', 'god first', 'trust god', 'born again',
        'saved by grace', 'walk with god', 'serve god', 'follow christ',
        'in jesus name', 'jesus christ', 'god loves you', 'thank god'
    ]
    
    # === HASHTAGS RELIGIEUX ===
    HASHTAGS = [
        '#jesus', '#christ', '#god', '#dieu', '#faith', '#foi', '#blessed', '#béni',
        '#christian', '#chrétien', '#bible', '#pray', '#prayer', '#prière',
        '#worship', '#louange', '#praise', '#gospel', '#évangile',
        '#ministry', '#ministère', '#church', '#église', '#amen',
        '#hallelujah', '#alleluia', '#godisgood', '#dieuEstBon',
        '#jesussaves', '#jésussauve', '#blessedandgrateful',
        '#faithoverfear', '#trustgod', '#praisegod', '#holyspirit',
        '#saintesprit', '#bornagain', '#savedbyGrace', '#godFirst',
        '#versetdujour', '#versetbiblique', '#parolededieu', '#christianlife',
        '#christianliving', '#christianquotes', '#christianinspiration',
        '#christianmotivation', '#godislove', '#jesuslovesyou', '#dailybible',
        '#dailyverse', '#dailydevotional', '#biblestudy', '#bibleverses',
        '#christianreels', '#christianblogger', '#christianwomen', '#christianmusic',
        '#joy', '#peace', '#grace', '#hope', '#love', '#trust', '#wisdom',
        '#christianfaith', '#christianfamily', '#christiancommunity', '#salvation',
        '#godsplan', '#godfirst', '#worshipgod', '#spiritualgrowth', '#holy',
        '#godbless', '#prayersanswered', '#christianlivingdaily', '#lifeofchrist',
        '#amenhallelujah', '#christianmindset', '#faithjourney', '#faithhope',
        '#jesuslives', '#biblequote', '#wordofgod', '#christianlove', '#christianpeace',
    ]
    
    # === EMOJIS RELIGIEUX ===
    EMOJIS = [
        '🙏', '✝️', '⛪', '📿', '✨', '🕊️', '👑', '💒', '📖',
        '🛐', '☪️', '✡️', '🔯', '🕎', '☦️', '⚛️'
    ]
    
    # === ABRÉVIATIONS INSTAGRAM ===
    INSTAGRAM_ABBREV = [
        'thx god', 'ty jesus', 'luv u god', 'god bless u', 'gbu',
        'omg', 'praise him', 'amen sis', 'blessed up', 'stay blessed',
        'god squad', 'team jesus', 'team jésus', 'christ gang'
    ]
    
    # === CODE-SWITCHING (FR/EN MIX) ===
    CODE_SWITCHING = [
        'jesus love', 'dieu love', 'blessed famille', 'faith strong',
        'god family', 'dieu family', 'jesus français', 'christ forever',
        'blessed life', 'vie blessed', 'faith journey', 'parcours foi'
    ]

    # === LIVRES BIBLIQUES (NOMS COMPLETS) ===
    BIBLE_BOOKS_FULL = {
        # Ancien Testament - Français
        'genèse': 'genesis', 'exode': 'exodus', 'lévitique': 'leviticus',
        'nombres': 'numbers', 'deutéronome': 'deuteronomy', 'josué': 'joshua',
        'juges': 'judges', 'ruth': 'ruth', '1 samuel': '1 samuel', '2 samuel': '2 samuel',
        '1 rois': '1 kings', '2 rois': '2 kings', '1 chroniques': '1 chronicles',
        '2 chroniques': '2 chronicles', 'esdras': 'ezra', 'néhémie': 'nehemiah',
        'esther': 'esther', 'job': 'job', 'psaumes': 'psalms', 'proverbes': 'proverbs',
        'ecclésiaste': 'ecclesiastes', 'cantique des cantiques': 'song of solomon',
        'ésaïe': 'isaiah', 'jérémie': 'jeremiah', 'lamentations': 'lamentations',
        'ézéchiel': 'ezekiel', 'daniel': 'daniel', 'osée': 'hosea', 'joël': 'joel',
        'amos': 'amos', 'abdias': 'obadiah', 'jonas': 'jonah', 'michée': 'micah',
        'nahum': 'nahum', 'habacuc': 'habakkuk', 'sophonie': 'zephaniah',
        'aggée': 'haggai', 'zacharie': 'zechariah', 'malachie': 'malachi',
        # Nouveau Testament - Français
        'matthieu': 'matthew', 'marc': 'mark', 'luc': 'luke', 'jean': 'john',
        'actes': 'acts', 'romains': 'romans', '1 corinthiens': '1 corinthians',
        '2 corinthiens': '2 corinthians', 'galates': 'galatians', 'éphésiens': 'ephesians',
        'philippiens': 'philippians', 'colossiens': 'colossians',
        '1 thessaloniciens': '1 thessalonians', '2 thessaloniciens': '2 thessalonians',
        '1 timothée': '1 timothy', '2 timothée': '2 timothy', 'tite': 'titus',
        'philémon': 'philemon', 'hébreux': 'hebrews', 'jacques': 'james',
        '1 pierre': '1 peter', '2 pierre': '2 peter', '1 jean': '1 john',
        '2 jean': '2 john', '3 jean': '3 john', 'jude': 'jude',
        'apocalypse': 'revelation',
        # Anglais
        'genesis': 'genèse', 'exodus': 'exode', 'leviticus': 'lévitique',
        'numbers': 'nombres', 'deuteronomy': 'deutéronome', 'joshua': 'josué',
        'judges': 'juges', '1 kings': '1 rois', '2 kings': '2 rois',
        '1 chronicles': '1 chroniques', '2 chronicles': '2 chroniques',
        'ezra': 'esdras', 'nehemiah': 'néhémie', 'psalms': 'psaumes',
        'proverbs': 'proverbes', 'ecclesiastes': 'ecclésiaste',
        'song of solomon': 'cantique des cantiques', 'isaiah': 'ésaïe',
        'jeremiah': 'jérémie', 'lamentations': 'lamentations', 'ezekiel': 'ézéchiel',
        'hosea': 'osée', 'joel': 'joël', 'obadiah': 'abdias', 'jonah': 'jonas',
        'micah': 'michée', 'habakkuk': 'habacuc', 'zephaniah': 'sophonie',
        'haggai': 'aggée', 'zechariah': 'zacharie', 'malachi': 'malachie',
        'matthew': 'matthieu', 'mark': 'marc', 'luke': 'luc', 'john': 'jean',
        'acts': 'actes', 'romans': 'romains', '1 corinthians': '1 corinthiens',
        '2 corinthians': '2 corinthiens', 'galatians': 'galates',
        'ephesians': 'éphésiens', 'philippians': 'philippiens',
        'colossians': 'colossiens', '1 thessalonians': '1 thessaloniciens',
        '2 thessalonians': '2 thessaloniciens', '1 timothy': '1 timothée',
        '2 timothy': '2 timothée', 'titus': 'tite', 'philemon': 'philémon',
        'hebrews': 'hébreux', 'james': 'jacques', '1 peter': '1 pierre',
        '2 peter': '2 pierre', '1 john': '1 jean', '2 john': '2 jean',
        '3 john': '3 jean', 'revelation': 'apocalypse'
    }

    # === ABRÉVIATIONS BIBLIQUES ===
    BIBLE_ABBREVIATIONS = {
        # Ancien Testament - Français
        'gen': 'genèse', 'ex': 'exode', 'lév': 'lévitique', 'lev': 'lévitique',
        'nb': 'nombres', 'num': 'numbers', 'dt': 'deutéronome', 'deut': 'deuteronomy',
        'jos': 'josué', 'josh': 'joshua', 'jg': 'juges', 'judg': 'judges',
        'rt': 'ruth', '1 s': '1 samuel', '1 sam': '1 samuel',
        '2 s': '2 samuel', '2 sam': '2 samuel', '1 r': '1 rois', '1 kgs': '1 kings',
        '2 r': '2 rois', '2 kgs': '2 kings', '1 ch': '1 chroniques', '1 chr': '1 chronicles',
        '2 ch': '2 chroniques', '2 chr': '2 chronicles', 'esd': 'esdras',
        'né': 'néhémie', 'neh': 'nehemiah', 'est': 'esther', 'ps': 'psaumes',
        'pr': 'proverbes', 'prov': 'proverbs', 'ec': 'ecclésiaste', 'eccl': 'ecclesiastes',
        'ct': 'cantique des cantiques', 'song': 'song of solomon',
        'és': 'ésaïe', 'isa': 'isaiah', 'jr': 'jérémie', 'jer': 'jeremiah',
        'lm': 'lamentations', 'lam': 'lamentations', 'éz': 'ézéchiel', 'ezek': 'ezekiel',
        'dn': 'daniel', 'dan': 'daniel', 'os': 'osée', 'hos': 'hosea',
        'jl': 'joël', 'am': 'amos', 'abd': 'abdias', 'obad': 'obadiah',
        'jon': 'jonas', 'mi': 'michée', 'mic': 'micah', 'na': 'nahum', 'nah': 'nahum',
        'ha': 'habacuc', 'hab': 'habakkuk', 'so': 'sophonie', 'zeph': 'zephaniah',
        'ag': 'aggée', 'hag': 'haggai', 'za': 'zacharie', 'zech': 'zechariah',
        'ml': 'malachie', 'mal': 'malachi',
        # Nouveau Testament - Français/Anglais
        'mt': 'matthieu', 'matt': 'matthew', 'mc': 'marc', 'lc': 'luc',
        'jn': 'jean', 'ac': 'actes', 'rm': 'romains', 'rom': 'romans',
        '1 co': '1 corinthiens', '1 cor': '1 corinthians',
        '2 co': '2 corinthiens', '2 cor': '2 corinthians',
        'ga': 'galates', 'gal': 'galatians', 'ep': 'éphésiens', 'eph': 'ephesians',
        'ph': 'philippiens', 'phil': 'philippians', 'col': 'colossiens',
        '1 th': '1 thessaloniciens', '1 thess': '1 thessalonians',
        '2 th': '2 thessaloniciens', '2 thess': '2 thessalonians',
        '1 tm': '1 timothée', '1 tim': '1 timothy',
        '2 tm': '2 timothée', '2 tim': '2 timothy',
        'tt': 'tite', 'phm': 'philémon', 'philem': 'philemon',
        'he': 'hébreux', 'heb': 'hebrews', 'jc': 'jacques', 'jas': 'james',
        '1 p': '1 pierre', '1 pet': '1 peter', '2 p': '2 pierre', '2 pet': '2 peter',
        '1 jn': '1 jean', '2 jn': '2 jean', '3 jn': '3 jean',
        'jd': 'jude', 'ap': 'apocalypse', 'rev': 'revelation'
    }

    @classmethod
    def get_all_keywords(cls) -> List[str]:
        """Retourne tous les mots-clés religieux"""
        all_lists = [
            cls.CORE_FRENCH, cls.RELIGIOUS_HIERARCHY, cls.CONCEPTS, cls.VALUES,
            cls.ETERNAL_CONCEPTS, cls.RELIGIOUS_PERSONS, cls.RITUALS,
            cls.LITURGICAL_FEASTS, cls.WORSHIP_PLACES, cls.BIBLICAL_TERMS,
            cls.RELIGIOUS_TITLES, cls.LITURGICAL_OBJECTS, cls.ORGANIZATIONAL,
            cls.LITURGICAL_MISC, cls.FRENCH_EXPRESSIONS, cls.ENGLISH_EXPRESSIONS,
            cls.HASHTAGS, cls.EMOJIS, cls.INSTAGRAM_ABBREV, cls.CODE_SWITCHING,
            list(cls.BIBLE_BOOKS_FULL.keys()), list(cls.BIBLE_BOOKS_FULL.values()),
            list(cls.BIBLE_ABBREVIATIONS.keys()), list(cls.BIBLE_ABBREVIATIONS.values())
        ]
        # Supprimer les doublons
        return list(set([keyword.lower() for sublist in all_lists for keyword in sublist]))


class NonReligiousKeywords:
    """Classe contenant tous les mots-clés non-religieux"""
    
    # === FÊTE & NIGHTLIFE ===
    PARTY_NIGHTLIFE = [
        'party', 'club', 'boîte', 'bar', 'nightlife', 'soirée',
        'drunk', 'ivre', 'ivresse', 'alcohol', 'alcool', 'beer', 'bière',
        'wine', 'vin', 'vodka', 'whiskey', 'cocktail', 'shot',
        'hangover', 'gueule de bois', 'wild', 'crazy', 'fou', 'folle',
        'entertainment', 'music', 'dance', 'concert', 'festival', 'movie',
        'cinema', 'theater', 'streaming', 'youtube', 'tiktok', 'instagram'
    ]
    
    # === SUBSTANCES & VICES ===
    SUBSTANCES = [
        'drugs', 'drogues', 'weed', 'cannabis', 'marijuana', 'joint',
        'smoking', 'fumer', 'cigarette', 'vape', 'hookah', 'chicha',
        'casino', 'gambling', 'jeu', 'pari', 'bet', 'poker', 'blackjack',
        'alcohol', 'alcool'
    ]
    
    # === SEXUALITÉ & RELATIONS ===
    SEXUALITY_RELATIONS = [
        'sexy', 'hot', 'chaud', 'chaude', 'horny', 'hookup', 'one night',
        'dating', 'tinder', 'bumble', 'rencontre', 'flirt', 'seduce',
        'booty', 'ass', 'butt', 'tits', 'boobs', 'seins', 'cul', 'fesses',
        'nudes', 'nsfw', 'adult', 'porn', 'xxx', 'strip', 'lingerie',
        'fuck', 'sex', 'sexe', 'baise', 'coucher', 'orgasm', 'orgasme',
        'relationship', 'marriage', 'divorce', 'family', 'friend',
        'romance', 'wedding', 'anniversary', 'birthday', 'celebration',
        'meeting', 'gathering', 'event', 'invitation', 'dinner'
    ]
    
    # === MATÉRIALISME & COMMERCE ===
    MATERIALISM_BUSINESS = [
        'money', 'argent', 'cash', 'rich', 'riche', 'wealth', 'fortune',
        'expensive', 'cher', 'luxury', 'luxe', 'brand', 'marque',
        'gucci', 'prada', 'louis vuitton', 'chanel', 'rolex',
        'lambo', 'ferrari', 'porsche', 'bmw', 'mercedes', 'audi',
        'buy', 'sell', 'shop', 'store', 'business', 'marketing', 'company',
        'promotion', 'discount', 'offer', 'deal', 'sale', 'advertisement',
        'commerce', 'profit', 'investment', 'finance', 'bank', 'credit', 'loan',
        'product', 'service', 'customer', 'client', 'market', 'trade', 'economy',
        'acheter', 'vendre', 'magasin', 'boutique', 'affaires', 'entreprise',
        'remise', 'offre', 'vente', 'publicité', 'investissement', 'banque',
        'crédit', 'prêt'
    ]
    
    # === POLITIQUE & SOCIAL ===
    POLITICS_SOCIAL = [
        'politics', 'government', 'election', 'vote', 'protest', 'democracy',
        'activism', 'social', 'volunteer', 'society',
        'liberal', 'conservative', 'left', 'right', 'politician', 'campaign',
        'law', 'legal', 'court', 'justice', 'rights', 'freedom', 'equality',
        'politique', 'gouvernement', 'élection', 'voter', 'manifestation',
        'démocratie', 'activisme', 'société',
        'bénévolat', 'libéral', 'conservateur', 'gauche', 'droite'
    ]
    
    # === TECHNIQUE & TECHNOLOGIE ===
    TECH_TECHNOLOGY = [
        'technology', 'software', 'programming', 'coding', 'developer', 'computer',
        'design', 'art', 'photography', 'video', 'editing', 'digital', 'internet',
        'website', 'app', 'mobile', 'data', 'artificial intelligence', 'robot',
        'innovation', 'startup', 'tech', 'gadget', 'device', 'smartphone',
        'technologie', 'logiciel', 'programmation', 'développeur', 'ordinateur',
        'numérique', 'site web', 'application', 'données', 'intelligence artificielle'
    ]
    
    # === ÉDUCATION & CARRIÈRE ===
    EDUCATION_CAREER = [
        'school', 'university', 'college', 'education', 'student', 'teacher',
        'degree', 'diploma', 'career', 'job', 'work', 'employment', 'salary',
        'interview', 'resume', 'professional', 'skill', 'training', 'course',
        'école', 'université', 'étudiant', 'professeur', 'diplôme', 'carrière',
        'travail', 'emploi', 'salaire', 'entretien', 'professionnel'
    ]
    
    # === SANTÉ & BIEN-ÊTRE ===
    HEALTH_WELLNESS = [
        'hospital', 'doctor', 'medicine', 'treatment', 'surgery', 'pharmacy',
        'diet', 'nutrition', 'exercise', 'health', 'wellness', 'medical',
        'vaccine', 'therapy', 'clinic', 'patient', 'diagnosis', 'symptom',
        'hôpital', 'médecin', 'médecine', 'traitement', 'chirurgie', 'pharmacie',
        'régime', 'nutrition', 'exercice', 'santé', 'bien-être', 'médical'
    ]
    
    # === TERMES GÉNÉRAUX NON RELIGIEUX ===
    GENERAL = [
        'secular', 'science', 'research', 'study', 'academic', 'scholarly',
        'evidence', 'fact', 'theory', 'hypothesis', 'experiment', 'analysis',
        'rational', 'logical', 'practical', 'material', 'physical', 'natural',
        'hobby', 'interest', 'passion', 'talent', 'skill', 'achievement',
        'goal', 'ambition', 'success', 'failure', 'challenge', 'opportunity'
    ]

    @classmethod
    def get_all_keywords(cls) -> List[str]:
        """Retourne tous les mots-clés non-religieux sans doublons"""
        all_lists = [
            cls.PARTY_NIGHTLIFE, cls.SUBSTANCES, cls.SEXUALITY_RELATIONS,
            cls.MATERIALISM_BUSINESS, cls.POLITICS_SOCIAL, cls.TECH_TECHNOLOGY,
            cls.EDUCATION_CAREER, cls.HEALTH_WELLNESS, cls.GENERAL
        ]
        # Aplatir et supprimer les doublons
        return list(set([keyword.lower() for sublist in all_lists for keyword in sublist]))


class ReligiousPatterns:
    """Classe contenant tous les patterns regex religieux"""
    
    RAW_PATTERNS = [
        r'\b(god|dieu)\s+(is|est)\s+(good|bon|great|grand|amazing|incroyable)\b',
        r'\b(jesus|jésus)\s+(christ|saves|sauve|love|aime|is|est)\b',
        r'\b(blessed|béni|bénie)\s+(and|et)\s+(grateful|reconnaissant|reconnaissante)\b',
        r'\b(faith|foi)\s+(over|avant|above|au-dessus)\s+(fear|peur|doubt|doute)\b',
        r'\b(praise|loue|louange|glory|gloire)\s+(god|dieu|him|le|lord|seigneur)\b',
        r'\b(thank|merci|thanks|remercie)\s+(god|dieu|jesus|jésus|lord|seigneur)\b',
        r'\b(trust|confiance|faire confiance)\s+(in\s+)?(god|dieu|jesus|jésus|lord|seigneur)\b',
        r'\b(saved|sauvé|sauvée)\s+(by|par)\s+(grace|grâce|jesus|jésus)\b',
        r'\b(holy|saint|sainte)\s+(spirit|esprit|ghost)\b',
        r'\b(word|parole)\s+(of|de)\s+(god|dieu)\b'
    ]
    
    @classmethod
    def get_compiled_patterns(cls) -> List[Pattern]:
        """Retourne les patterns compilés"""
        return [re.compile(pattern, re.IGNORECASE) for pattern in cls.RAW_PATTERNS]


class NonReligiousPatterns:
    """Classe contenant tous les patterns regex non-religieux"""
    
    RAW_PATTERNS = [
        r'\b(party)\s+(all|toute)\s+(night|nuit)\b',
        r'\b(get|être)\s+(drunk|ivre|high)\b',
        r'\b(make|gagner|faire)\s+(money|argent)\s+(fast|vite|quickly|rapidement)\b',
        r'\b(fuck|putain|merde)\s+(this|that|ça|cela)\b',
        r'\b(show|montrer)\s+(off|que)\b',
        r'\b(get|avoir)\s+(rich|riche)\s+(quick|vite|quickly|rapidement)\b',
        r'\b(one|une)\s+(night|nuit)\s+(stand|aventure)\b',
        r'\b(hook|brancher)\s+(up|avec)\b',
        r'\b(religion|god|dieu)\s+(is|est)\s+(fake|faux|bullshit|connerie)\b'
    ]
    
    @classmethod
    def get_compiled_patterns(cls) -> List[Pattern]:
        """Retourne les patterns compilés"""
        return [re.compile(pattern, re.IGNORECASE) for pattern in cls.RAW_PATTERNS]


class CommercialPatterns:
    """Classe contenant des patterns commerciaux spécifiques"""
    
    RAW_PATTERNS = [
        r'\b(buy|acheter|shop|magasin|store|boutique)\b',
        r'\b(sell|vendre|sale|vente|discount|remise|offer|offre)\b',
        r'\b(money|argent|cash|rich|riche|wealth|fortune)\b',
        r'\b(luxury|luxe|expensive|cher|brand|marque)\b',
        r'\b(business|affaires|entreprise|company|société)\b',
        r'\b(promotion|promotionnel|advertisement|publicité)\b',
        r'\b(garantie|guarantee|résultats|results|efficace|effective)\b',
        r'\b(révolutionnaire|revolutionary|innovation|breakthrough)\b',
        r'\b(lien\s+en\s+bio|link\s+in\s+bio|swipe\s+up)\b', 
        r'#(ad|pub|sponsored|promo|affiliate|collab)',
        r'\b(disponible\s+sur|available\s+at|shop\s+now)\b',
        r'\b(acheter|buy|shop|commande|order|purchase)\b',
        r'\b(code\s+promo|promo\s+code|discount\s+code)\b',
        r'\b(promo|promotion|discount|réduction|offre)\b',
        r'\b(sponsorisé|sponsored|pub|ad|partenariat|partnership)\b',
        r'\b(investment|investissement|finance|financier|bank|banque|credit|crédit|loan|prêt)\b'
    ]
    
    @classmethod
    def get_compiled_patterns(cls) -> List[Pattern]:
        """Retourne les patterns compilés"""
        return [re.compile(pattern, re.IGNORECASE) for pattern in cls.RAW_PATTERNS]


class BotPatterns:
    """Classe contenant des patterns spécifiques aux bots/spams"""
    
    RAW_PATTERNS = [
        r'\b(follow|suivre|follow me|suivez-moi|like|aime|comment|commente)\b',
        r'\b(check|vérifier|check out|voir|visit|visiter)\b',
        r'\b(dm|message direct|direct message|mp)\b',
        r'\b(subscribe|s\'abonner|subscribe to|abonnez-vous à)\b',
        r'\b(giveaway|concours|contest|cadeau|freebie)\b',
        r'\b(link\s+in\s+bio|lien\s+en\s+bio)\b',
        r'\b(new post|nouveau post|new video|nouvelle vidéo)\b',
        r'\b(tag|identifier|tag me|identifie-moi)\b',
        r'\b(follow for follow|f4f|follow 4 follow|like for like|l4l)\b',
        r'\b(shoutout|shout out|mention spéciale)\b',
        r'\b(viral|trending|tendance)\b',
        r'\b(thanks\s+for\s+following|merci\s+de\s+me\s+suivre)\b',
        r'\b(visit my profile|visitez mon profil|check my profile|voir mon profil)\b'
    ]

    @classmethod
    def get_compiled_patterns(cls) -> List[Pattern]:
        """Retourne les patterns compilés"""
        patterns = []
        patterns.append(re.compile(r'[\U0001F600-\U0001F64F]{3,}'))
        patterns.append(re.compile(r'(#\w+\s*){10,}'))
        
        # Patterns normaux avec IGNORECASE
        for pattern in cls.RAW_PATTERNS:
            patterns.append(re.compile(pattern, re.IGNORECASE))
        return patterns


class PersonalAuthencityPatterns:
    """Classe contenant des patterns spécifiques à l'authenticité personnelle"""
    
    RAW_PATTERNS = [
        r'\b(real|vrai|authentic|authentique|genuine|sincere|sincère)\b',
        r'\b(fake|faux|imitation|counterfeit|fraudulent|fraude)\b',
        r'\b(trustworthy|fiable|reliable|digne de confiance)\b',
        r'\b(liar|menteur|menteuse|deceitful|trompeur|trompeuse)\b',
        r'\b(honest|honnête|truthful|véritable|frank|franc)\b',
        r'\b(deceptive|trompeur|misleading|mensonger)\b',
        r'\b(sincere apology|excuses sincères|regret sincère)\b',
        r'\b(genuine article|véritable article|real deal|vrai marché)\b',
        r'\b(je\s+pense|i\s+think|mon\s+opinion|my\s+opinion)\b',
        r'\b(pour\s+moi|for\s+me|à\s+mon\s+avis|in\s+my\s+view)\b',
        r'\b(j\'ai\s+vécu|i\s+experienced|ma\s+vie|my\s+life)\b',
        r'\b(je\s+crois|i\s+believe|je\s+suis\s+convaincu|i\s+am\s+convinced)\b',
        r'\b(ému|touché|moved|grateful|reconnaissant)\b',
        r'\b(fier|proud|heureux|happy|triste|sad)\b',
        r'\b(ma\s+famille|my\s+family|mes\s+enfants|my\s+kids)\b',
        r'\b(chez\s+moi|at\s+home|mon\s+travail|my\s+work)\b',
    ]
    
    @classmethod
    def get_compiled_patterns(cls) -> List[Pattern]:
        """Retourne les patterns compilés"""
        return [re.compile(pattern, re.IGNORECASE) for pattern in cls.RAW_PATTERNS]
    

class NaturalLanguagePatterns:
    """Classe contenant des patterns spécifiques au langage naturel"""
    
    RAW_PATTERNS = [
        r'\b(I|Je|we|nous|my|mon|our|notre|me|moi|us|nous)\b',
        r'\b(feel|ressentir|felt|ressenti|think|penser|thought|pensé)\b',
        r'\b(believe|croire|believed|cru|know|savoir|knew|su)\b',
        r'\b(see|voir|saw|vu|looked\s+at|regardé)\b',
        r'\b(understand|comprendre|understood|compris)\b',
        r'\b(want|vouloir|wanted|voulu|need|required)\b',
        r'\b(love|aimer|loved|aimé|like|aimer bien)\b',
        r'\b(hate|détester|hated|détesté)\b',
        r'\b(happy|heureux|joyful|joyeux|sad|triste)\b',
        r'\b(angry|en colère|furious|furieux)\b',
        r'\b(excited|excité|thrilled|ravi)\b',
        r'\b(scared|effrayé|frightened|apeuré)\b',
        r'\b(bored|ennuyé|ennuyeux)\b',
        r'\b(confused|confus|perplexed|perplexe)\b',
        r'\b(proud|fier)\b',
        r'\b(sorry for my bad french)\b',
        r'\b(euh|um|hmm|well|bon|enfin|actually)\b',
        r'\b(ouais|yeah|genre|like|vraiment|really|super|awesome)\b',
        r'\b(j\'ai|j\'étais|c\'est|n\'est|don\'t|can\'t|won\'t)\b',
        r'\b(du coup|so|alors|well|bon|good|ok|okay)\b',
        r'\b(I\'m|you\'re|we\'re|they\'re|I\'ve|you\'ve)\b'
    ]
    
    @classmethod
    def get_compiled_patterns(cls) -> List[Pattern]:
        """Retourne les patterns compilés"""
        return [re.compile(pattern, re.IGNORECASE) for pattern in cls.RAW_PATTERNS]
    

class ProfileThemes:
    """Classe pour détecter les thèmes d'un texte de profil Instagram ou similaire."""
    
    # Patterns compilés pour chaque thème
    THEME_PATTERNS: Dict[str, Pattern] = {
        'photography': re.compile(r'\b(photo|photographie|photographer|appareil|camera)\b', re.IGNORECASE),
        'travel': re.compile(r'\b(voyage|travel|trip|aventure|explorer|discover)\b', re.IGNORECASE),
        'food': re.compile(r'\b(cuisine|food|restaurant|chef|cooking|manger)\b', re.IGNORECASE),
        'fitness': re.compile(r'\b(fitness|sport|gym|training|musculation|yoga)\b', re.IGNORECASE),
        'fashion': re.compile(r'\b(mode|fashion|style|look|outfit|clothes)\b', re.IGNORECASE),
        'art': re.compile(r'\b(art|artistique|créatif|design|painting|drawing)\b', re.IGNORECASE),
        'music': re.compile(r'\b(musique|music|musician|chant|guitar|piano)\b', re.IGNORECASE),
        'business': re.compile(r'\b(business|entrepreneur|company|startup|work)\b', re.IGNORECASE),
        'family': re.compile(r'\b(famille|family|kids|enfants|parents|maman|papa)\b', re.IGNORECASE),
        'lifestyle': re.compile(r'\b(lifestyle|vie|life|quotidien|daily|routine)\b', re.IGNORECASE)
    }

    @classmethod
    def extract_themes(cls, text: str) -> Set[str]:
        """Extrait les thèmes détectables dans un texte de profil."""
        if not text:
            return set()
        
        text_lower = text.lower()
        detected_themes = set()
        for theme, pattern in cls.THEME_PATTERNS.items():
            if pattern.search(text_lower):
                detected_themes.add(theme)
        return detected_themes


class StudentKeywords:
    """Classe contenant des mots-clés spécifiques aux étudiants"""
    
    # === ÉTUDIANTS & VIE ÉTUDIANTE ===
    STUDENT_KEYWORDS = [
        # === STATUT ÉTUDIANT ===
    'étudiant', 'étudiante', 'student', 'élève', 'pupil',
    'lycéen', 'lycéenne', 'high school student', 'collégien', 'collégienne',
    'undergraduate', 'premier cycle', 'graduate', 'postgraduate',
    'doctorant', 'phd', 'boursier', 'scholarship student',
    'alumni', 'anciens élèves',
    
    # === DIPLÔMES ET NIVEAUX D'ÉTUDES ===
    'bac', 'baccalauréat', 'but', 'iut', 'bts',
    'licence', 'bachelor',
    'master', 'master 1', 'master 2', 'm1', 'm2',
    'doctorat', 'doctorate', 'phd', 'thèse', 'thesis',
    'diplôme', 'degree', 'certification',
    'ingénieur', 'ingenior', 'engineer',
    
    # === ÉTABLISSEMENTS ET LIEUX ===
    'université', 'university', 'fac', 'faculté', 'faculty',
    'campus', 'école', 'school', 'institut', 'institute',
    'école doctorale', 'doctoral school',
    'amphi', 'amphithéâtre', 'auditorium', 'lecture hall',
    'bibliothèque', 'library', 'bib',
    'salle de classe', 'classroom',
    'labo', 'laboratoire', 'laboratory',
    'cafétéria', 'cafeteria', 'resto u', 'crous',
    'département', 'department',
    
    # === VIE ACADÉMIQUE - COURS ===
    'cours', 'class', 'lecture', 'cours magistral',
    'seminar', 'séminaire', 'conférence', 'conference',
    'td', 'travaux dirigés', 'tutorial',
    'tp', 'travaux pratiques', 'practical work',
    'atelier', 'workshop',
    
    # === VIE ACADÉMIQUE - ÉVALUATIONS ===
    'exam', 'examen', 'test', 'quiz', 'partiel', 'midterm', 'final',
    'devoir', 'homework', 'assignment',
    'projet', 'project', 'mémoire', 'dissertation',
    'exposé', 'presentation', 'oral',
    'soutenance', 'defense', 'defense oral',
    'note', 'grade', 'résultat', 'result',
    'moyenne', 'average', 'gpa',
    'crédits ects', 'ects credits', 'ects',
    
    # === PROGRAMMES ET FILIÈRES ===
    'filière', 'program', 'track', 'major',
    'spécialisation', 'specialization', 'minor',
    'formation', 'training',
    'inscriptions', 'registration', 'enrollment',
    'semestre', 'semester', 'trimestre', 'quarter', 'session',
    'année scolaire', 'school year', 'academic year',
    'universitaire', 'academic',
    
    # === RECHERCHE ET PUBLICATION ===
    'recherche', 'research',
    'publication', 'research paper', 'article scientifique',
    'étude', 'study', 'analyse', 'analysis',
    'expérimentation', 'experimentation',
    
    # === PROFESSEURS ET ENCADREMENT ===
    'professeur', 'professor', 'prof',
    'enseignant', 'teacher', 'instructor',
    'maître de conférences', 'assistant professor',
    'chargé de cours', 'lecturer',
    'directeur de thèse', 'thesis supervisor',
    'tuteur', 'tutor', 'mentor',
    
    # === STAGES ET ALTERNANCE ===
    'stage', 'internship',
    'alternance', 'work-study', 'apprenticeship',
    'entreprise', 'company',
    'mission', 'assignment', 'task',
    
    # === FINANCEMENT ===
    'bourse', 'scholarship', 'grant',
    'prêt étudiant', 'student loan',
    'aide financière', 'financial aid',
    'job étudiant', 'student job', 'part-time job',
    
    # === LOGEMENT ===
    'logement étudiant', 'student housing',
    'résidence', 'residence', 'dorm', 'dortoir',
    'coloc', 'colocation', 'roommate', 'colocataire',
    'studio', 'appartement', 'apartment',
    
    # === VIE ASSOCIATIVE ===
    'association étudiante', 'student association',
    'club étudiant', 'student club',
    'bde', 'bureau des étudiants', 'student union',
    'événement étudiant', 'student event',
    'soirée étudiante', 'student party',
    
    # === MOBILITÉ INTERNATIONALE ===
    'mobilité internationale', 'international mobility',
    'erasmus', 'erasmus+',
    'échange', 'exchange', 'exchange program',
    'semestre à l\'étranger', 'semester abroad',
    
    # === ORGANISATION ET PLANNING ===
    'emploi du temps', 'schedule', 'timetable', 'planning',
    'rentrée', 'back to school',
    'vacances scolaires', 'school holidays', 'break',
    'pause café', 'coffee break',
    'groupe de travail', 'study group', 'groupe d\'étude',
    
    # === MÉTHODES D'ÉTUDE ===
    'révision', 'revision', 'réviser', 'study', 'étudier',
    'bachoter', 'cram', 'cramming',
    'fiche de révision', 'study notes', 'summary',
    'bibliographie', 'bibliography', 'références',
    
    # === EXPRESSIONS ET JARGON ÉTUDIANT ===
    'vie étudiante', 'student life',
    'galère étudiante', 'broke student', 'fauché', 'broke',
    'deadline', 'date limite', 'due date',
    'rush', 'all-nighter', 'nuit blanche',
    'procrastination', 'procrastiner', 'procrastinate',
    'stress exam', 'stress examens', 'exam stress',
    'panique', 'panic', 'stressed out',
    'bourré de travail', 'swamped with work', 'débordé',
    'ras-le-bol', 'fed up', 'burn-out',
    'motivation', 'motivé', 'motivated',
    'réussite', 'success', 'échec', 'failure'
        
    ]


    
    @classmethod
    def get_all_keywords(cls) -> List[str]:
        """Retourne tous les mots-clés liés aux étudiants"""
        all_lists = [cls.STUDENT_KEYWORDS]
        return list(set([keyword.lower() for sublist in all_lists for keyword in sublist]))
    


class StudentPatterns:
    """Classe contenant des patterns regex spécifiques aux étudiants"""
    
    RAW_PATTERNS = [
        # === STATUT ET IDENTITÉ ÉTUDIANTE ===
        r'\b(je\s+suis|i\s+am|i\'m)\s+(étudiant|étudiante|student|en\s+licence|en\s+master|en\s+doctorat)\b',
        r'\b(étudiant|student)\s+(en|in)\s+(licence|master|doctorat|bachelor|phd|ingénieur)\b',
        r'\b(première|deuxième|troisième)\s+année\b',
        r'\b(first|second|third)\s+year\s+(student|étudiant)\b',
        r'\b(l1|l2|l3|m1|m2)\b',
        
        # === DIPLÔMES ET PARCOURS ===
        r'\b(obtenir|get|avoir|recevoir)\s+(mon|ma|my)\s+(diplôme|degree|licence|bachelor|master)\b',
        r'\b(préparer|preparing)\s+(un|une|a|my)\s+(licence|master|doctorat|diplôme|thesis|thèse)\b',
        r'\b(finir|terminer|finish|complete)\s+(mes\s+études|my\s+studies|ma\s+formation)\b',
        r'\b(validé|validated|réussi|passed)\s+(mon|ma|my)\s+(année|semestre|exam|examen)\b',
        
        # === VIE ACADÉMIQUE - COURS ===
        r'\b(assister|aller|go\s+to|attend)\s+(à\s+)?(un\s+)?(cours|class|lecture|td|tp)\b',
        r'\b(cours|class|lecture)\s+(de|d\'|of|in)\s+\w+\b',
        r'\b(avoir|have|got)\s+(cours|class|lecture)\s+(aujourd\'hui|today|demain|tomorrow)\b',
        r'\b(mon|my)\s+(cours|class)\s+(préféré|favorite|favourit)\b',
        r'\b(sécher|skip|manquer|miss)\s+(les?\s+)?(cours|class|classes)\b',
        
        # === EXAMENS ET ÉVALUATIONS ===
        r'\b(passer|take|avoir|have)\s+(un|mon|my|l\'|the)\s+(exam|examen|test|partiel)\b',
        r'\b(réviser|study|révisions|studying)\s+(pour|for)\s+(l\'|le|mon|my|the)\s+(exam|examen|test|partiel)\b',
        r'\b(stressé|stressed|paniqué|anxious)\s+(par|about|pour)\s+(l\'|le|mon|les|my)\s+(exam|examen|exams)\b',
        r'\b(réussir|pass|rater|fail|échouer)\s+(à|at|mon|my|l\'|the)\s+(exam|examen|test)\b',
        r'\b(avoir|got|obtenir|get)\s+(une\s+bonne|une\s+mauvaise|a\s+good|a\s+bad)\s+note\b',
        r'\b(note|grade|résultat|result)\s+(de|of)\s+\d+\b',
        
        # === DEVOIRS ET PROJETS ===
        r'\b(faire|do|finish|terminer|rendre|submit)\s+(mon|mes|my|the)\s+(devoir|devoirs|homework|assignment|projet|project)\b',
        r'\b(deadline|date\s+limite)\s+(pour|for|de|of)\s+(le|mon|my)\s+(projet|devoir|assignment)\b',
        r'\b(travailler|work|bosser)\s+(sur|on)\s+(mon|my|un|a)\s+(projet|mémoire|thesis|dissertation)\b',
        r'\b(soutenance|defense)\s+(de|of)\s+(mon|ma|my)\s+(mémoire|thesis|projet)\b',
        
        # === CAMPUS ET LIEUX ===
        r'\b(à\s+la|at\s+the|sur\s+le|on)\s+(fac|faculté|campus|university|université)\b',
        r'\b(aller|go|être|be)\s+(à\s+la|at|to\s+the)\s+(bib|bibliothèque|library)\b',
        r'\b(dans|in)\s+(l\'|le|mon|my)\s+(amphi|amphithéâtre|lecture\s+hall)\b',
        r'\b(au|at\s+the|dans\s+le)\s+(labo|laboratoire|laboratory)\b',
        r'\b(manger|eat|déjeuner|lunch)\s+(au|at)\s+(resto\s+u|crous|cafétéria|cafeteria)\b',
        
        # === STAGES ET ALTERNANCE ===
        r'\b(chercher|looking\s+for|trouver|found)\s+(un|a|my|mon)\s+(stage|internship)\b',
        r'\b(faire|do|doing)\s+(mon|my|un|a)\s+(stage|internship)\s+(chez|at|en|in)\b',
        r'\b(être\s+en|in|doing)\s+(alternance|work-study|apprenticeship)\b',
        r'\b(entreprise|company)\s+(d\'accueil|host)\b',
        
        # === FINANCEMENT ===
        r'\b(demander|apply\s+for|obtenir|get|receive)\s+(une|a|my)\s+(bourse|scholarship)\b',
        r'\b(job\s+étudiant|student\s+job|petit\s+boulot)\b',
        r'\b(payer|pay|financer|finance)\s+(mes\s+études|my\s+studies|la\s+scolarité|tuition)\b',
        r'\b(prêt\s+étudiant|student\s+loan)\b',
        
        # === LOGEMENT ÉTUDIANT ===
        r'\b(chercher|looking\s+for|trouver|found)\s+(un|a)\s+(logement|appartement|studio|housing)\b',
        r'\b(résidence|dorm|dortoir)\s+(universitaire|étudiante|student)\b',
        r'\b(vivre\s+en|live\s+in|être\s+en)\s+(coloc|colocation|shared\s+flat)\b',
        r'\b(loyer|rent|charges)\s+(étudiant|student)\b',
        
        # === VIE ASSOCIATIVE ===
        r'\b(membre|member)\s+(du|of|de\s+l\')\s+(bde|bureau\s+des\s+étudiants|student\s+union)\b',
        r'\b(président|vice-président|secretary)\s+(du|of)\s+(bde|club)\b',
        r'\b(événement|event|soirée|party)\s+(étudiant|student|étudiante)\b',
        r'\b(intégration|freshers|integration)\s+(des\s+)?(nouveaux|new\s+students)\b',
        
        # === MOBILITÉ INTERNATIONALE ===
        r'\b(partir|go|aller|going)\s+(en|on|à)\s+(erasmus|échange|exchange)\b',
        r'\b(semestre|semester|année)\s+(à\s+l\'étranger|abroad)\b',
        r'\b(étudier|study|studying)\s+(à\s+l\'étranger|abroad|en|in)\s+\w+\b',
        
        # === EMPLOI DU TEMPS ===
        r'\b(emploi\s+du\s+temps|schedule|timetable|planning)\s+(chargé|busy|full|de\s+la\s+semaine)\b',
        r'\b(cours|class)\s+(de|from)\s+\d+h\s+(à|to)\s+\d+h\b',
        r'\b(semaine|week)\s+(de|of)\s+(cours|classes|exams|examens)\b',
        
        # === RENTRÉE ET PÉRIODES ===
        r'\b(rentrée|back\s+to\s+school)\s+(universitaire|scolaire|académique)\b',
        r'\b(début|start)\s+(du|of)\s+(semestre|semester|trimestre)\b',
        r'\b(vacances|holidays|break)\s+(scolaires|universitaires|university|de\s+noël|de\s+pâques)\b',
        r'\b(semaine\s+de\s+partiels|exam\s+week|semaine\s+d\'examens)\b',
        
        # === MÉTHODES D'ÉTUDE ===
        r'\b(réviser|study|révisions)\s+(toute\s+la\s+nuit|all\s+night|jusqu\'à\s+tard)\b',
        r'\b(nuit\s+blanche|all-nighter)\s+(pour|for|de)\s+(réviser|study|exams)\b',
        r'\b(groupe|study\s+group)\s+(de\s+travail|d\'étude|de\s+révision)\b',
        r'\b(bachoter|cram|cramming)\s+(pour|for)\s+(l\'exam|the\s+exam)\b',
        
        # === GALÈRES ÉTUDIANTES ===
        r'\b(vie|life)\s+(d\'étudiant|étudiante|of\s+a\s+student|student)\b',
        r'\b(galère|struggle)\s+(d\'étudiant|étudiante|student)\b',
        r'\b(fauché|broke|sans\s+argent|no\s+money)\s+#(student|étudiant)\b',
        r'\b(stress|stressé|stressed)\s+(étudiant|student|des\s+examens)\b',
        r'\b(procrastination|procrastiner)\s+(étudiant|student)\b',
        r'\b(burn-out|burn\s+out|épuisé|exhausted)\s+(étudiant|student)\b',
        r'\b(survie|survival|survivre|survive)\s+(en|in|à\s+la)\s+(fac|université|university)\b',
        
        # === MOTIVATION ET RÉUSSITE ===
        r'\b(motivé|motivated|motivée)\s+(pour|for)\s+(réussir|succeed|mes\s+études)\b',
        r'\b(objectif|goal|dream)\s+(de|to|is\s+to)\s+(devenir|become|être|be)\b',
        r'\b(fierté|proud|fier|fière)\s+(de|of)\s+(mon|my)\s+(parcours|journey|réussite)\b',
        r'\b(diplômé|graduated|diplômée)\s+(de|from)\s+\w+\b',
        
        # === EXPRESSIONS COURANTES ===
        r'\b(c\'est\s+la\s+vie\s+étudiante|that\'s\s+student\s+life)\b',
        r'\b(typique\s+d\'étudiant|typical\s+student|life\s+of\s+a\s+student)\b',
        r'\b(étudiant\s+en|student\s+in)\s+(médecine|droit|ingénierie|sciences|lettres|commerce)\b'
    ]
    
    @classmethod
    def get_compiled_patterns(cls) -> List[Pattern]:
        """Retourne les patterns compilés"""
        return [re.compile(pattern, re.IGNORECASE) for pattern in cls.RAW_PATTERNS]



class KeywordManager:
    """Gestionnaire principal pour tous les mots-clés et patterns"""
    
    def __init__(self):
        self.religious_keywords = ReligiousKeywords.get_all_keywords()
        self.non_religious_keywords = NonReligiousKeywords.get_all_keywords()
        self.religious_patterns = ReligiousPatterns.get_compiled_patterns()
        self.non_religious_patterns = NonReligiousPatterns.get_compiled_patterns()
        self.commercial_patterns = CommercialPatterns.get_compiled_patterns()
        self.bot_patterns = BotPatterns.get_compiled_patterns()
        self.personal_authencity_patterns = PersonalAuthencityPatterns.get_compiled_patterns()
        self.natural_language_patterns = NaturalLanguagePatterns.get_compiled_patterns()
        self.student_keywords = StudentKeywords.get_all_keywords()
        self.student_patterns = StudentPatterns.get_compiled_patterns()
        
        # Jours de la semaine multilingues
        self.days_of_week = {
            'fr': ['lundi', 'mardi', 'mercredi', 'jeudi', 'vendredi', 'samedi', 'dimanche'],
            'en': ['monday', 'tuesday', 'wednesday', 'thursday', 'friday', 'saturday', 'sunday']
        }
        self.suspicious_temporal_patterns = {
            'too_regular': 'Publications à intervalles trop réguliers',
            'night_posting': 'Publications fréquentes la nuit',
            'burst_posting': 'Rafales de publications',
            'no_variance': 'Aucune variation dans les horaires'
        }
    
    def get_religious_keywords(self) -> List[str]:
        """Retourne tous les mots-clés religieux"""
        return self.religious_keywords
    
    def get_non_religious_keywords(self) -> List[str]:
        """Retourne tous les mots-clés non-religieux"""
        return self.non_religious_keywords
    
    def get_religious_patterns(self) -> List[Pattern]:
        """Retourne tous les patterns religieux compilés"""
        return self.religious_patterns
    
    def get_non_religious_patterns(self) -> List[Pattern]:
        """Retourne tous les patterns non-religieux compilés"""
        return self.non_religious_patterns
    
    def get_commercial_patterns(self) -> List[Pattern]:
        """Retourne tous les patterns commerciaux compilés"""
        return self.commercial_patterns
    
    def get_bot_patterns(self) -> List[Pattern]:
        """Retourne tous les patterns bots/spams compilés"""
        return self.bot_patterns
    
    def get_personal_authencity_patterns(self) -> List[Pattern]:
        """Retourne tous les patterns d'authenticité personnelle compilés"""
        return self.personal_authencity_patterns
    
    def get_natural_language_patterns(self) -> List[Pattern]:
        """Retourne tous les patterns de langage naturel compilés"""
        return self.natural_language_patterns
    
    def get_days_of_week(self, lang: str = 'fr') -> List[str]:
        """Retourne les jours de la semaine dans la langue spécifiée (fr/en)"""
        return self.days_of_week.get(lang, self.days_of_week['fr'])
    
    def get_suspicious_temporal_patterns(self) -> Dict[str, str]:
        """Retourne les descriptions des patterns temporels suspects"""
        return self.suspicious_temporal_patterns
    
    def get_student_keywords(self) -> List[str]:
        """Retourne tous les mots-clés liés aux étudiants"""
        return self.student_keywords
    
    def get_student_patterns(self) -> List[Pattern]:
        """Retourne tous les patterns étudiants compilés"""
        return self.student_patterns