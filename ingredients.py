"""Understand ingredient lines for the shopping list, "What can I cook?" and
ingredient highlighting: the amount and unit at the start of a line, and which
core ingredient it is.

Each INGREDIENTS entry is (pattern, name, aisle, staple). The first pattern that
matches a line wins, so specific entries ("spring onion", "lemongrass") come
before general ones ("onion", "lemon"). The pattern is also used in the browser
to find the ingredient in method steps, so keep it to plain words, | and \\b.
Staples (salt, pepper, oil, sugar, water, MSG) are assumed to be in the pantry.
Add an entry when a new recipe brings an ingredient the table doesn't know;
unknown lines still work, they just shop under "Other" by their own name.
"""

import re

# Sections in the order you'd walk a Coles or Woolworths: fresh food round the edge first,
# then the aisles, then the fridges and freezers at the end, and the bottle shop last.
(PRODUCE, BAKERY, DELI, MEAT, PASTA, WORLD, SPICES, BAKING, SAUCES, TINS, OILS, SNACKS,
 DAIRY, FROZEN, LIQUOR, OTHER) = (
    "Fruit & veg", "Bakery", "Deli", "Meat & seafood", "Pasta, rice & noodles", "International foods",
    "Herbs & spices", "Baking & eggs", "Sauces, spreads & stock", "Tins & jars", "Oils & vinegars",
    "Snacks & sweets", "Dairy & fridge", "Freezer", "Bottle shop", "Other")
AISLES = (PRODUCE, BAKERY, DELI, MEAT, PASTA, WORLD, SPICES, BAKING, SAUCES, TINS, OILS, SNACKS,
          DAIRY, FROZEN, LIQUOR, OTHER)

INGREDIENTS = [
    # Skip: pointers rather than things to buy.
    (r"\bone topping\b|\bsee topping|\bpan juices\b", None, None, True),
    (r"\bwater\b", "Water", SAUCES, True),
    # Stocks, sauces and pastes named after other ingredients go first.
    (r"\bchicken bouillon\b|\bchicken stock powder\b", "Chicken stock powder", SAUCES, False),
    (r"\bchicken stock\b", "Chicken stock", SAUCES, False),
    (r"\bfish sauce\b", "Fish sauce", WORLD, False),
    (r"\bsweet chilli sauce\b", "Sweet chilli sauce", SAUCES, False),
    (r"\bchilli crisp\b", "Chilli crisp", WORLD, False),
    (r"\bsriracha\b|\bhot sauce\b", "Hot sauce", SAUCES, False),
    (r"\bsambal belacan\b|\bsambal\b", "Sambal belacan", WORLD, False),
    (r"\bdark soy\b", "Dark soy sauce", WORLD, False),
    (r"\bsoy sauce\b", "Soy sauce", WORLD, False),
    (r"\boyster sauce\b", "Oyster sauce", WORLD, False),
    # Ready-made sauces and kits for the basics (basics/), before "butter" and "tomato".
    (r"\bbutter chicken\b", "Butter chicken simmer sauce", WORLD, False),
    (r"\btaco kit\b", "Taco kit", WORLD, False),
    # Fresh sauce sits in the fridge beside the fresh pasta; Mutti jars are in the pasta aisle.
    (r"\bfresh pasta sauce\b", "Fresh pasta sauce", DAIRY, False),
    (r"\bmutti\b", "Mutti pasta sauce", PASTA, False),
    (r"\bravioli\b|\btortellini\b", "Fresh ravioli", DAIRY, False),
    (r"\bhot roast chicken\b", "Hot roast chicken", DELI, False),
    (r"\bcoleslaw kit\b", "Coleslaw kit", PRODUCE, False),
    (r"\bsalad mix\b", "Salad mix", PRODUCE, False),
    (r"\bbread rolls?\b", "Bread rolls", BAKERY, False),
    (r"\bcrumbed fish\b|\bfish fingers\b", "Frozen crumbed fish", FROZEN, False),
    (r"\b(?:oven|frozen) chips\b", "Frozen chips", FROZEN, False),
    (r"\bbeef sausages?\b", "Beef sausages", MEAT, False),
    (r"\bmeat pies?\b", "Frozen meat pies", FROZEN, False),
    (r"\bschnitzels?\b", "Crumbed chicken schnitzels", MEAT, False),
    (r"\bfrozen dumplings\b", "Frozen dumplings", FROZEN, False),
    (r"\bfrozen pizzas?\b", "Frozen pizzas", FROZEN, False),
    (r"\blaksa paste\b", "Laksa paste", WORLD, False),
    (r"\btartare sauce\b", "Tartare sauce", SAUCES, False),
    (r"\bbean sprouts\b", "Bean sprouts", PRODUCE, False),
    (r"\bbok choy\b", "Bok choy", PRODUCE, False),
    (r"\bfalafel\b", "Falafel", DAIRY, False),
    (r"\bhummus\b", "Hummus", DAIRY, False),
    (r"\bwraps?\b", "Wraps", BAKERY, False),
    (r"\brefried beans\b", "Refried beans", WORLD, False),
    (r"\bsalsa\b", "Salsa", WORLD, False),
    (r"\bfrozen mixed vegetables\b", "Frozen mixed vegetables", FROZEN, False),
    (r"\bvegie burger patties\b|\bveggie burger patties\b", "Frozen vegie burger patties", FROZEN, False),
    (r"\bburger buns?\b", "Burger buns", BAKERY, False),
    (r"\bcheese slices?\b", "Cheese slices", DAIRY, False),
    (r"\bkorma\b", "Korma simmer sauce", WORLD, False),
    # Australian tomato sauce and ketchup are different products, so they shop separately.
    (r"\bketchup\b", "Ketchup", SAUCES, False),
    (r"\btomato sauce\b", "Tomato sauce", SAUCES, False),
    (r"\bpassata\b", "Tomato passata", TINS, False),
    (r"\bsun-dried tomato(es)?\b|\bsun dried tomato(es)?\b", "Sun-dried tomatoes", TINS, False),
    (r"\bcherry tomatoes\b", "Cherry tomatoes", PRODUCE, False),
    (r"\btomato paste\b", "Tomato paste", TINS, False),
    (r"\bchickpeas\b", "Tinned chickpeas", TINS, False),
    # Fresh, unlike the tinned tomatoes below.
    (r"\bmedium tomato(es)?\b", "Tomatoes", PRODUCE, False),
    (r"\btomato(es)?\b", "Tinned tomatoes", TINS, False),
    (r"\bkidney beans\b", "Red kidney beans", TINS, False),
    (r"\bcannellini\b", "Cannellini beans", TINS, False),
    (r"\bstock cubes?\b|\bbouillon\b", "Beef stock cubes", SAUCES, False),
    (r"\bstrawberry jelly\b", "Aeroplane strawberry jelly", BAKING, False),
    (r"\borange jelly\b", "Aeroplane orange jelly", BAKING, False),
    (r"\bblancmange\b", "Strawberry blancmange", BAKING, False),
    (r"\bgravox\b|\bgravy mix\b", "Gravox Traditional Gravy Mix", SAUCES, False),
    (r"\bcustard\b", "Bird's custard powder", BAKING, False),
    (r"\bmandarin", "Tinned mandarins", TINS, False),
    (r"\bflake\b", "Flake chocolate", SNACKS, False),
    (r"\bchocolate\b", "Dark chocolate", BAKING, False),
    (r"\bvanilla\b", "Vanilla extract", BAKING, False),
    (r"\bjam rolls?\b", "Jam rolls", BAKERY, False),
    (r"\bsausages?\b", "Pork sausages", MEAT, False),
    (r"\bdripping\b", "Beef dripping", MEAT, False),
    (r"\bduck fat\b|\bgoose fat\b", "Duck fat", MEAT, False),
    (r"\bcointreau\b", "Cointreau", LIQUOR, False),
    (r"\bgolden curry\b|\bcurry blocks?\b", "Golden Curry blocks", WORLD, False),
    (r"\bsushi seasoning\b", "Sushi seasoning", WORLD, False),
    (r"\bnori\b", "Nori sheets", WORLD, False),
    (r"\btonkatsu sauce\b", "Tonkatsu sauce", WORLD, False),
    (r"\bpickled ginger\b", "Pickled ginger", WORLD, False),
    (r"\bwasabi\b", "Wasabi", WORLD, False),
    (r"\bkarashi\b|\benglish mustard\b|\bjapanese mustard\b", "Japanese or English mustard", WORLD, False),
    (r"\bpanko\b", "Panko breadcrumbs", WORLD, False),
    (r"\bcaesar dressing\b", "Caesar dressing", SAUCES, False),
    (r"\bthousand island\b", "Thousand island dressing", SAUCES, False),
    (r"\bitalian seasoning\b", "Italian seasoning", SPICES, False),
    (r"\bevaporated milk\b", "Evaporated milk", TINS, False),
    (r"\bmilk powder\b", "Skim milk powder", BAKING, False),
    (r"\bcoconut milk\b|\bcoconut cream\b", "Coconut milk", WORLD, False),
    (r"\bred curry paste\b", "Red curry paste", WORLD, False),
    (r"\bcurry paste\b", "Yellow curry paste", WORLD, False),
    (r"\bcurry powder\b", "Curry powder", SPICES, False),
    (r"\bpeanut butter\b", "Peanut butter", SAUCES, False),
    (r"\bpeanuts\b", "Roasted peanuts", SNACKS, False),
    (r"\btamarind\b", "Tamarind paste", WORLD, False),
    (r"\bworcestershire\b", "Worcestershire sauce", SAUCES, False),
    (r"\bchutney\b", "Mrs Ball's chutney", WORLD, False),
    (r"\bhoney\b", "Honey", SAUCES, False),
    (r"\byuzu\b", "Yuzu juice", WORLD, False),
    (r"\bmaple syrup\b", "Maple syrup", SAUCES, False),
    (r"\bmustard seeds\b", "Black mustard seeds", SPICES, False),
    (r"\bdijon\b|\bmustard\b", "Dijon mustard", SAUCES, False),
    (r"\bkewpie\b", "Kewpie mayonnaise", WORLD, False),
    (r"\bmayonnaise\b", "Mayonnaise", SAUCES, False),
    (r"\bdashi\b", "Dashi powder", WORLD, False),
    (r"\bmsg\b", "MSG", WORLD, True),
    (r"\bbicarb(onate)?\b|\bbaking soda\b", "Bicarb soda", BAKING, False),
    (r"\bdesiccated coconut\b", "Desiccated coconut", BAKING, False),
    (r"\bpine nuts?\b", "Pine nuts", BAKING, False),
    (r"\bcashew", "Cashew nuts", BAKING, False),
    (r"\byeast\b", "Dried yeast", BAKING, False),
    # Oils and vinegars (before avocado, sesame and peanut).
    (r"\bolive oil\b", "Olive oil", OILS, True),
    (r"\bsesame oil\b", "Sesame oil", WORLD, False),
    (r"\bpeanut oil\b", "Peanut oil", OILS, True),
    (r"\bsunflower oil\b", "Sunflower oil", OILS, True),
    (r"\boil\b", "Neutral oil", OILS, True),
    (r"\bbalsamic\b", "Balsamic vinegar", OILS, False),
    (r"\brice vinegar\b", "Rice vinegar", WORLD, False),
    (r"\bblack vinegar\b|\bblack chinese vinegar\b", "Chinese black vinegar", WORLD, False),
    (r"\bvinegar\b", "White wine vinegar", OILS, False),
    # Wine and spirits (before orange and rice).
    (r"\bgrand marnier\b|\borange liqueur\b", "Grand Marnier", LIQUOR, False),
    (r"\bsake\b", "Cooking sake", WORLD, False),
    (r"\bshaoxing\b|\brice wine\b", "Shaoxing wine", WORLD, False),
    (r"\bmirin\b", "Mirin", WORLD, False),
    (r"\bwhite wine\b", "White wine", LIQUOR, False),
    (r"\bred wine\b", "Red wine", LIQUOR, False),
    # Meat and seafood.
    (r"\bsnapper\b|\bwhole fish\b", "Whole snapper", MEAT, False),
    (r"\bsalmon\b", "Salmon fillets", MEAT, False),
    # Before chicken: tonkatsu is "pork loin steaks, or chicken".
    (r"\bpork loin\b", "Pork loin steaks", MEAT, False),
    (r"\bchicken wings\b", "Chicken wings", MEAT, False),
    (r"\bchicken thighs?\b", "Chicken thighs", MEAT, False),
    (r"\bchicken breasts?\b", "Chicken breasts", MEAT, False),
    (r"\bwhole chicken\b", "Whole chicken", MEAT, False),
    (r"\bduck\b", "Duck breasts", MEAT, False),
    (r"\bleg ham\b|\bham\b", "Leg ham", DELI, False),
    (r"\bguanciale\b", "Guanciale", DELI, False),
    (r"\bbacon\b", "Streaky bacon", DELI, False),
    (r"\bkabana\b", "Kabana", DELI, False),
    (r"\bnduja\b", "'Nduja", DELI, False),
    (r"\bpork mince\b", "Pork mince", MEAT, False),
    (r"\bbeef mince\b", "Beef mince", MEAT, False),
    (r"\bpork belly\b", "Pork belly with loin", MEAT, False),
    (r"\bflank\b|\bskirt\b|\bsteak\b", "Beef steak", MEAT, False),
    # Bread, pasta and rice (egg noodles before eggs, flours before plain flour).
    (r"\bwonton\b|\bdumpling wrappers\b", "Wonton or dumpling wrappers", DAIRY, False),
    (r"\bcorn chips\b", "Corn chips", SNACKS, False),
    (r"\begg noodles\b|\blo mein\b", "Egg noodles", PASTA, False),
    (r"\bvermicelli\b", "Rice vermicelli", PASTA, False),
    (r"\blasagne sheets\b", "Fresh lasagne sheets", DAIRY, False),
    (r"\bfettuccine\b", "Dried fettuccine", PASTA, False),
    (r"\brisoni\b|\borzo\b", "Risoni", PASTA, False),
    (r"\bfileja\b", "Fileja pasta", PASTA, False),
    (r"\bfusilli\b|\bspiral pasta\b", "Spiral pasta (fusilli)", PASTA, False),
    (r"\bspaghetti\b|\brigatoni\b", "Spaghetti or rigatoni", PASTA, False),
    (r"\btortillas\b", "Corn tortillas", WORLD, False),
    (r"\bsushi rice\b", "Sushi rice", WORLD, False),
    (r"\brice\b", "Rice", PASTA, False),
    (r"\bself-raising\b", "Self-raising flour", BAKING, False),
    (r"\bshokupan\b", "Shokupan (Japanese milk bread)", BAKERY, False),
    (r"\bcavatappi\b", "Cavatappi pasta", PASTA, False),
    (r"\bshin ramyun\b", "Shin Ramyun noodles", WORLD, False),
    (r"\binstant ramen\b|\bramen noodles\b", "Instant ramen noodles", PASTA, False),
    (r"\bbread flour\b", "Bread flour", BAKING, False),
    (r"\btipo 00 flour\b|\btipo 00\b", "Tipo 00 flour", BAKING, False),
    (r"\bgram\b|\bchickpea\b", "Gram (chickpea) flour", WORLD, False),
    (r"\bcornflour\b|\bcornstarch\b|\bpotato starch\b", "Cornflour", BAKING, False),
    (r"\bflour\b", "Plain flour", BAKING, False),
    (r"\bcob loa(f|ves)\b|\bcobs?\b", "Small cob loaves", BAKERY, False),
    (r"\bnaan\b", "Naan bread", BAKERY, False),
    (r"\bbaguettes?\b", "White baguettes", BAKERY, False),
    (r"\bbread\b", "Bread", BAKERY, False),
    # Dairy and eggs.
    (r"\beggs?\b", "Eggs", BAKING, False),
    (r"\bbutter\b", "Butter", DAIRY, False),
    # Before cream: "Dutch cream" is a potato.
    (r"\bpotato(es)?\b", "Potatoes", PRODUCE, False),
    (r"\bsour cream\b", "Sour cream", DAIRY, False),
    (r"\bcream\b", "Thickened cream", DAIRY, False),
    (r"\byoghurt\b", "Greek yoghurt", DAIRY, False),
    (r"\bmilk\b", "Milk", DAIRY, False),
    (r"\bmozzarella\b", "Mozzarella", DAIRY, False),
    (r"\bcolby\b", "Colby cheese", DAIRY, False),
    (r"\bcheddar\b", "Cheddar", DAIRY, False),
    (r"\bpecorino\b", "Pecorino", DELI, False),
    (r"\bparmesan\b|\bparmigiano\b", "Parmesan", DELI, False),
    (r"\bpaneer\b", "Paneer", DAIRY, False),
    (r"\bfeta\b", "Feta", DAIRY, False),
    (r"\bcheese\b", "Grated cheese", DAIRY, False),
    # Spices (seeds and ground before the fresh herb; garlic powder before garlic).
    (r"\bcoriander seeds\b", "Coriander seeds", SPICES, False),
    (r"\bground coriander\b", "Ground coriander", SPICES, False),
    (r"\bcumin\b", "Cumin", SPICES, False),
    (r"\bdried sichuan red chillies\b|\bdried chillies\b", "Dried red chillies", WORLD, False),
    (r"\bsichuan pepper|\bsichuan red pepper", "Sichuan peppercorns", WORLD, False),
    (r"\bgarlic powder\b", "Garlic powder", SPICES, False),
    (r"\bonion powder\b", "Onion powder", SPICES, False),
    (r"\boregano\b", "Dried oregano", SPICES, False),
    (r"\bsmoked paprika\b", "Smoked paprika", SPICES, False),
    (r"\bpaprika\b", "Paprika", SPICES, False),
    (r"\bgaram masala\b", "Garam masala", SPICES, False),
    (r"\bturmeric\b", "Turmeric", SPICES, False),
    (r"\bgochugaru\b", "Gochugaru", WORLD, False),
    (r"\bchilli flakes\b", "Chilli flakes", SPICES, False),
    (r"\bchilli powder\b", "Chilli powder", SPICES, False),
    (r"\bcayenne\b", "Cayenne pepper", SPICES, False),
    (r"\bshichimi\b", "Shichimi togarashi", WORLD, False),
    (r"\bcinnamon\b", "Cinnamon sticks", SPICES, False),
    (r"\bcardamom\b", "Green cardamom pods", SPICES, False),
    (r"\ballspice\b", "Ground allspice", SPICES, False),
    (r"\bnutmeg\b", "Nutmeg", SPICES, False),
    (r"\bfennel\b", "Fennel pollen or seeds", SPICES, False),
    (r"\bsesame seeds\b", "Sesame seeds", SPICES, False),
    (r"\bsalt\b", "Salt", SPICES, True),
    (r"\bwhite pepper\b", "Ground white pepper", SPICES, False),
    (r"\bpepper(corns)?\b", "Pepper", SPICES, True),
    # Fruit and veg (specific before general).
    (r"\bspring onions?\b|\bgreen onions?\b|\bscallions?\b", "Spring onions", PRODUCE, False),
    (r"\beschallot\b|\bshallot\b", "Eschallot", PRODUCE, False),
    (r"\bred onion\b", "Red onion", PRODUCE, False),
    (r"\bwhite onion\b", "White onion", PRODUCE, False),
    (r"\bonions?\b", "Brown onions", PRODUCE, False),
    (r"\bgarlic\b", "Garlic", PRODUCE, False),
    (r"\bwhole cloves\b|\bcloves, whole\b", "Whole cloves", SPICES, False),
    (r"\bginger\b", "Fresh ginger", PRODUCE, False),
    (r"\blemongrass\b", "Lemongrass", PRODUCE, False),
    (r"\bmakrut\b|\blime leaves\b", "Makrut lime leaves", PRODUCE, False),
    (r"\blimes?\b", "Limes", PRODUCE, False),
    (r"\blemons?\b", "Lemons", PRODUCE, False),
    (r"\boranges?\b", "Oranges", PRODUCE, False),
    (r"\bavocados?\b", "Avocados", PRODUCE, False),
    (r"\bstrawberries\b", "Strawberries", PRODUCE, False),
    (r"\bchillies\b|\bchilli\b", "Fresh red chillies", PRODUCE, False),
    (r"\bjalape", "Jalapeño", PRODUCE, False),
    (r"\bcarrots?\b", "Carrots", PRODUCE, False),
    (r"\bleeks?\b", "Leeks", PRODUCE, False),
    (r"\bcelery\b", "Celery", PRODUCE, False),
    (r"\bcucumber\b", "Cucumber", PRODUCE, False),
    (r"\basparagus\b", "Asparagus", PRODUCE, False),
    (r"\bpeas and corn\b", "Frozen peas and corn", FROZEN, False),
    (r"\bfrozen peas\b", "Frozen peas", FROZEN, False),
    (r"\bpumpkin\b", "Butternut pumpkin", PRODUCE, False),
    (r"\brocket\b", "Baby rocket", PRODUCE, False),
    (r"\bspinach\b", "Baby spinach", PRODUCE, False),
    (r"\bcos\b", "Cos lettuce", PRODUCE, False),
    (r"\bdrum cabbage\b", "Drum cabbage", PRODUCE, False),
    (r"\bmushrooms?\b", "Mushrooms", PRODUCE, False),
    (r"\bcoleslaw\b", "Coleslaw", DELI, False),
    (r"\bcorn kernels\b", "Corn kernels", FROZEN, False),
    (r"\blettuce\b|\bcabbage\b|\bsalad greens\b", "Lettuce and cabbage", PRODUCE, False),
    (r"\bcurry leaves\b", "Curry leaves", PRODUCE, False),
    (r"\bcoriander\b", "Coriander", PRODUCE, False),
    (r"\bmint\b", "Mint", PRODUCE, False),
    (r"\bparsley\b", "Parsley", PRODUCE, False),
    (r"\bbasil\b", "Basil", PRODUCE, False),
    (r"\brosemary\b", "Rosemary", PRODUCE, False),
    (r"\bchives\b", "Chives", PRODUCE, False),
    (r"\bthyme\b", "Thyme", PRODUCE, False),
    (r"\bsugar\b", "Sugar", BAKING, True),
]
# Everyday shopping that isn't in a recipe, for things typed straight onto the shopping list
# ("ravioli", "pasta sauce", "dishwashing liquid"). Checked after INGREDIENTS; first match wins.
GROCERIES = [
    # Fresh pasta and the fresh sauces sold beside it, in the fridge.
    (r"\bravioli\b|\btortellini\b|\bgnocchi\b|\bfresh pasta\b|\bpasta sauce\b|\bpesto\b", DAIRY),
    (r"\bbolognese\b|\bsalsa\b|\bjar\b", TINS),
    (r"\bsauce\b|\bketchup\b|\bjam\b|\bvegemite\b|\bnutella\b|\bspread\b|\bstock\b|\bgravy\b", SAUCES),
    (r"\bpasta\b|\bpenne\b|\blasagne\b|\bnoodles?\b|\bcouscous\b|\bquinoa\b", PASTA),
    (r"\bcereal\b|\bweet-?bix\b|\boats\b|\bmuesli\b|\bcoffee\b|\btea\b|\bmilo\b", SNACKS),
    (r"\bchips\b|\bbiscuits?\b|\bcrackers?\b|\bchocolate\b|\blollies\b|\bnuts\b|\bpopcorn\b", SNACKS),
    (r"\bjuice\b|\bsoft drink\b|\bsoda\b|\bcordial\b|\bmineral water\b|\bsparkling\b|\bcoke\b", SNACKS),
    (r"\bbeer\b|\bwine\b|\bcider\b|\bgin\b|\bvodka\b|\bwhisk(e)?y\b|\brum\b|\bprosecco\b", LIQUOR),
    (r"\bice cream\b|\bfrozen\b|\bice\b|\bpizza\b|\bchips\b|\bnuggets\b", FROZEN),
    (r"\byoghurt\b|\bcheese\b|\bmilk\b|\bcream\b|\bbutter\b|\bdips?\b|\bhummus\b|\btofu\b", DAIRY),
    (r"\bbread\b|\brolls?\b|\bwraps?\b|\bcrumpets?\b|\bmuffins?\b|\bbagels?\b|\bcroissants?\b", BAKERY),
    (r"\bham\b|\bsalami\b|\bprosciutto\b|\bolives?\b|\bpastrami\b|\bturkey slices\b", DELI),
    (r"\bchicken\b|\bbeef\b|\bpork\b|\blamb\b|\bmince\b|\bsteak\b|\bsausages?\b|\bfish\b|\bprawns?\b", MEAT),
    (r"\bapples?\b|\bbananas?\b|\bgrapes\b|\bberries\b|\bsalad\b|\btomato(es)?\b|\bonions?\b|\bveg", PRODUCE),
    (r"\bflour\b|\bsugar\b|\beggs?\b|\bbaking\b|\bcake\b", BAKING),
    (r"\btins?\b|\bcans?\b|\bbeans\b|\btuna\b|\bsoup\b|\bchickpeas\b|\blentils\b", TINS),
    (r"\bwrap\b|\bfoil\b|\bbaking paper\b|\bbags\b|\btoilet\b|\bpaper towel\b|\bliquid\b|\btissues\b|"
     r"\btoothpaste\b|\bshampoo\b|\bsoap\b|\bbatteries\b", OTHER),
]

# Everyday items suggested as you type on the shopping list, alongside every ingredient above.
GROCERY_SUGGESTIONS = (
    "Ravioli", "Tortellini", "Gnocchi", "Pasta sauce", "Pesto", "Salsa", "Jam", "Vegemite", "Nutella",
    "Penne", "Couscous", "Quinoa", "Cereal", "Weet-Bix", "Oats", "Muesli", "Coffee", "Tea", "Milo",
    "Chips", "Biscuits", "Crackers", "Chocolate", "Lollies", "Nuts", "Popcorn", "Juice", "Soft drink",
    "Mineral water", "Beer", "White wine", "Cider", "Ice cream", "Frozen pizza", "Frozen chips", "Ice",
    "Yoghurt", "Cheese slices", "Dip", "Hummus", "Tofu", "Bread rolls", "Wraps", "Crumpets",
    "English muffins", "Bagels", "Croissants", "Salami", "Prosciutto", "Olives", "Sliced ham", "Lamb",
    "Prawns", "Fish fillets", "Apples", "Bananas", "Grapes", "Berries", "Salad mix", "Tomatoes",
    "Tinned tuna", "Soup", "Chickpeas", "Lentils", "Baked beans", "Toilet paper", "Paper towel",
    "Dishwashing liquid", "Laundry liquid", "Bin bags", "Cling wrap", "Foil", "Baking paper",
    "Sandwich bags", "Tissues", "Toothpaste", "Shampoo", "Soap", "Batteries",
)

# Ingredient names that differ by country, for the Australia / UK / US switch on recipe pages
# and the shopping list. The book is written in Australian names; (pattern, US, UK, lines_only).
# "$1" carries a plural "s" through. lines_only entries swap only in ingredient lines, where the
# meaning is certain (a word that names one thing in a list but something else in prose).
NAMES = [
    (r"\bcornflour\b", "cornstarch", "cornflour", False),
    (r"\bplain flour\b", "all-purpose flour", "plain flour", False),
    (r"\bself-raising flour\b", "self-rising flour", "self-raising flour", False),
    (r"\bspring onion(s?)\b", "scallion$1", "spring onion$1", False),
    (r"\bbicarb soda\b", "baking soda", "bicarbonate of soda", False),
    (r"\bthickened (?:or pure )?cream\b", "heavy cream", "double cream", False),
    (r"\bbrown onion(s?)\b", "yellow onion$1", "brown onion$1", False),
    (r"\beschallot(s?)\b", "shallot$1", "shallot$1", False),
    (r"\bcapsicum(s?)\b", "bell pepper$1", "pepper$1", False),
    (r"\b(oven|frozen) chips\b", "$1 fries", "$1 chips", True),
    (r"\bvegie\b", "veggie", "veggie", False),
    (r"\bbok choy\b", "bok choy", "pak choi", False),
    (r"\bcaster sugar\b", "superfine sugar", "caster sugar", False),
    (r"\bicing sugar\b", "powdered sugar", "icing sugar", False),
    (r"\b(beef|pork|chicken) mince\b", "ground $1", "$1 mince", False),
    (r"\bprawn(s?)\b", "shrimp", "prawn$1", False),
    (r"\bcos lettuce\b", "romaine lettuce", "cos lettuce", False),
    (r"\bstreaky bacon\b", "bacon", "streaky bacon", False),
    (r"\bfresh coriander\b|\bcoriander (leaves|sprigs)\b", "cilantro", "fresh coriander", False),
    (r"\bchilli flakes\b", "red pepper flakes", "chilli flakes", False),
    (r"\bzucchini\b", "zucchini", "courgette", False),
    (r"\beggplant(s?)\b", "eggplant$1", "aubergine$1", False),
    (r"\brocket\b", "arugula", "rocket", False),
    (r"\bbeetroot\b", "beet", "beetroot", False),
    (r"\bcob loa(f|ves)\b", "round loa$1", "cob loa$1", False),
    (r"\btinned\b", "canned", "tinned", False),
]


def name_variants(line):
    """Regex alternatives for the US and UK names of anything in this line, so method steps
    written in either still link back to it."""
    out = []
    for pattern, us, uk, _ in NAMES:
        m = re.search(pattern, line, re.I)
        if not m:
            continue
        group = m.group(1) if m.groups() else None
        for name in (us, uk):
            # A plural "(s?)" stays optional; a captured word ("beef") is filled in.
            fill = "s?" if group in ("", "s") else re.escape((group or "").lower())
            alt = r"\b" + re.escape(name.lower()).replace(r"\$1", "$1").replace("$1", fill).replace(r"\ ", " ") + r"\b"
            if alt not in out:
                out.append(alt)
    return out


COMPILED = [(re.compile(p, re.I), p, name, aisle, staple) for p, name, aisle, staple in INGREDIENTS]

FRACTIONS = {"½": 0.5, "¼": 0.25, "¾": 0.75, "⅓": 1 / 3, "⅔": 2 / 3, "⅛": 0.125}
NUMBER = r"(?:\d+(?:\.\d+)?[½¼¾⅓⅔⅛]?|[½¼¾⅓⅔⅛])"
MEASURES = {"kg": ("g", 1000), "g": ("g", 1), "l": ("ml", 1000), "ml": ("ml", 1),
            "tbsp": ("tsp", 3), "tsp": ("tsp", 1)}
COUNTS = ("cloves", "clove", "cm", "head", "bunch", "sticks", "stick", "sprigs", "sprig", "stalks",
          "rashers", "pieces", "piece", "sachet", "pack")
LEADING = re.compile(rf"^({NUMBER})(?:\s*[–-]\s*({NUMBER}))?\s*(kg|g|ml|l|tbsp|tsp|{'|'.join(COUNTS)})?\b", re.I)


# Words too generic to link an ingredient to a method step on their own.
GENERIC_LAST = {"sauce", "oil", "seeds", "powder", "flakes", "leaves", "juice", "stock", "onion", "onions?",
                "flour", "paste", "wine", "crisp", "thighs?", "wings", "mince", "cream", "sheets", "noodles",
                "pepper", "syrup", "tomatoes", "ham", "steak", "fish", "chilli"}
GENERIC_FIRST = {"sweet", "dark", "light", "fresh", "whole", "red", "white", "ground", "black", "spring", "green",
                 "olive", "sesame", "peanut", "sunflower", "fish", "rice", "egg", "leg", "orange", "lime", "tomato",
                 "cherry", "baby", "bread", "self-raising", "tipo", "corn", "desiccated", "maple", "oyster", "chicken",
                 "curry"}


# Of GENERIC_FIRST, words that name the ingredient well enough on their own in a recipe that
# has only one ingredient starting with them ("coriander, cumin, sesame and mustard seeds").
LOOSE_FIRST = ("sesame", "peanut", "sunflower")


def link_loose_words(items):
    """Let a bare LOOSE_FIRST word in the method link to the recipe's only ingredient with it."""
    for item in items:
        word = (item["n"] or "").lower().split(" ")[0]
        others = [o for o in items if o is not item and word in (o["n"] or "").lower()]
        if word in LOOSE_FIRST and not others and rf"\b{word}\b" not in item["p"].split("|"):
            item["p"] += rf"|\b{word}\b"
    return items


CHICKEN_CUTS = r"(thigh|wing|breast|drumstick|fillet|mince|tenderloin)"
CHICKEN_KINDS = {"whole", "hot", "roast", "rotisserie", "barbecued", "free-range"}
DESCRIBING = {"whole", "fresh", "ground", "dark", "light", "sweet", "red", "white", "black", "green", "baby",
              "desiccated", "self-raising"}


def highlight_pattern(pattern):
    """The table pattern plus the telling word of each phrase ("desiccated coconut" ->
    coconut, "chicken thighs" -> chicken), so method steps that say it shorter still link."""
    # Split on top-level "|" only, so a group like "loa(f|ves)" stays whole.
    alternatives, depth, start = [], 0, 0
    for i, ch in enumerate(pattern):
        depth += {"(": 1, ")": -1}.get(ch, 0)
        if ch == "|" and depth == 0:
            alternatives.append(pattern[start:i])
            start = i + 1
    alternatives.append(pattern[start:])
    extra = []
    for alt in alternatives:
        words = alt.replace(r"\b", "").replace(",", "").split()
        if len(words) < 2 or words[-1] in DESCRIBING:
            continue  # "cloves, whole": "the whole ham" isn't the cloves
        if words[-1] == "chicken" and not set(words[:-1]) <= CHICKEN_KINDS:
            continue  # "butter chicken" sauce: "the chicken" is the meat
        if words[-1] not in GENERIC_LAST:
            extra.append(rf"\b{words[-1]}\b")
        elif words[0] not in GENERIC_FIRST:
            extra.append(rf"\b{words[0]}\b")
        elif words[0] == "chicken" and re.match(CHICKEN_CUTS, words[-1]):
            extra.append(r"\bchicken\b")  # "the chicken" is the meat, never the stock
    return "|".join(alternatives + [e for e in extra if e not in alternatives])


def number(text):
    """'1½' -> 1.5, '½' -> 0.5, '2.5' -> 2.5."""
    frac = FRACTIONS.get(text[-1], 0)
    whole = text[:-1] if frac else text
    return (float(whole) if whole else 0) + frac


def parse_line(line):
    """Amount, unit, core ingredient and aisle for one ingredient line.

    Returns a dict: t (the line), n (shopping name or None to skip), a (aisle),
    s (staple), p (pattern to find it in method text), q (amount, upper end of a
    range, or None), u (unit: g, ml, tsp, a count word like 'cloves', or None).
    """
    item = {"t": line, "n": None, "a": OTHER, "s": False, "p": "", "q": None, "u": None}
    for rx, pattern, name, aisle, staple in COMPILED:
        if rx.search(line):
            item.update(n=name, a=aisle, s=staple, p=highlight_pattern(pattern) if name else "")
            if name:
                extra = [v for v in name_variants(line) if v not in item["p"].split("|")]
                if extra:
                    item["p"] = "|".join([item["p"]] + extra)
                # Yolks and whites are their own line beside whole eggs: link the whole phrase.
                part = re.search(r"\begg (yolk|white)s?\b", line, re.I)
                if part:
                    item["p"] = rf"\begg {part.group(1)}s?\b|\b{part.group(1)}s?\b|" + item["p"]
            break
    else:
        # Unknown ingredient: shop for it by its own words, minus amounts and prep notes.
        bare = re.sub(rf"^{NUMBER}(\s*[–-]\s*{NUMBER})?\s*(\w+\b)?\s*(\([^)]*\))?\s*", "", line)
        item["n"] = re.split(r",|\(| or ", bare)[0].strip().capitalize() or line
    if item["n"] is None:
        return item
    m = LEADING.match(line)
    if m:
        amount = number(m.group(2) or m.group(1))
        unit = (m.group(3) or "").lower()
        if unit in MEASURES:
            base, factor = MEASURES[unit]
            item["q"], item["u"] = amount * factor, base
        else:
            item["q"], item["u"] = amount, unit or None
        # "5 garlic cloves" names its count after the ingredient: same unit as "5 cloves garlic".
        if not unit:
            after = re.match(rf"^\S+(?:\s*[–-]\s*\S+)?\s+\w+\s+({'|'.join(COUNTS)})\b", line, re.I)
            if after:
                item["u"] = after.group(1).lower()
    return item


# Typical supermarket packs of what week plans share, for the savings estimate on each plan:
# shopping name, pack size, how many pack units one recipe unit is ("" for a line with no
# unit, also used for "to serve" lines with no amount), and the pack's usual price in
# Australia (A$, Coles/Woolworths), the UK (£, Tesco/Sainsbury's) and the US ($). Fresh food
# saves because the rest of the pack would go off; jars and packets because the second and
# third dinner use the one already bought. Loose produce bought one at a time (a lemon, a
# tomato) and tins used whole save nothing, so aren't listed. Prices drift up from
# PRICES_CHECKED by FOOD_INFLATION a year (AU, UK, US) until they're checked again.
PRICES_CHECKED = "2026-11-16"
# A lunch from leftovers instead of a bought one, per portion: about A$15 / £6.50 / $14 to
# buy, less about A$5 / £2 / $4 to cook (AU, UK, US).
LUNCH_SAVING = (10, 4.5, 10)
FOOD_INFLATION = (0.03, 0.035, 0.025)
SPICE_JAR = (40, {"tsp": 2.5, "": 1}, (3.00, 1.00, 3.00))  # a 40 g jar of ground spice or dried herbs
PACKS = [
    ("Bread", 20, {"": 1}, (3.80, 1.40, 3.50)),  # a sliced loaf
    ("Naan bread", 4, {"": 1}, (3.50, 1.00, 3.00)),
    ("Butter", 250, {"g": 1, "": 15}, (6.00, 2.20, 2.75)),
    ("Thickened cream", 300, {"ml": 1, "": 30}, (3.00, 1.60, 3.50)),
    ("Milk", 2000, {"ml": 1, "": 50}, (3.20, 1.50, 2.50)),
    ("Grated cheese", 250, {"g": 1, "": 40}, (5.00, 2.50, 3.50)),
    ("Mozzarella", 250, {"g": 1}, (5.00, 1.50, 4.00)),
    ("Sour cream", 300, {"g": 1, "ml": 1, "": 60}, (3.00, 1.20, 2.50)),
    ("Streaky bacon", 250, {"g": 1, "rashers": 25}, (6.00, 2.50, 5.50)),
    ("Parmesan", 150, {"g": 1, "": 20}, (6.00, 3.00, 6.00)),
    ("Pecorino", 150, {"g": 1, "": 20}, (7.00, 3.50, 7.00)),
    ("Spring onions", 6, {"": 1, "bunch": 6}, (2.50, 0.65, 1.00)),  # a bunch
    ("Garlic", 10, {"": 1, "clove": 1, "cloves": 1, "head": 10, "tsp": 1}, (1.50, 0.35, 0.60)),  # a bulb
    ("Carrots", 7, {"": 1}, (2.00, 0.60, 1.50)),  # 1 kg bag
    ("Brown onions", 6, {"": 1}, (3.00, 0.90, 2.50)),  # 1 kg bag
    ("Coriander", 1, {"": 0.5, "bunch": 1}, (3.00, 0.80, 1.00)),
    ("Parsley", 1, {"": 0.5, "bunch": 1}, (3.00, 0.80, 1.00)),
    ("Mint", 1, {"": 0.5, "bunch": 1, "pack": 1}, (3.00, 0.80, 2.00)),
    ("Fresh ginger", 100, {"g": 1, "cm": 5, "tsp": 5, "": 30}, (3.00, 0.60, 0.80)),
    ("Fresh red chillies", 8, {"": 1, "tsp": 0.5}, (3.00, 0.70, 1.50)),  # a bag
    ("Potatoes", 10, {"": 1, "g": 0.005}, (5.00, 1.60, 4.00)),  # 2 kg bag
    ("Lettuce and cabbage", 1, {"": 1}, (3.00, 0.75, 2.00)),
    ("Cherry tomatoes", 250, {"g": 1, "": 125}, (4.00, 1.20, 3.00)),  # a punnet
    ("Baby spinach", 120, {"g": 1}, (3.50, 1.00, 3.00)),
    ("Chicken thighs", 500, {"g": 1, "": 125}, (9.00, 3.50, 5.00)),
    ("Beef mince", 500, {"g": 1}, (8.00, 3.50, 6.00)),
    ("Beef steak", 500, {"g": 1}, (15.00, 7.00, 10.00)),
    ("Pork mince", 500, {"g": 1}, (7.00, 3.00, 5.00)),
    ("Beef dripping", 250, {"g": 1}, (3.50, 1.50, 5.00)),
    ("Frozen peas", 1000, {"g": 1}, (3.00, 1.00, 2.00)),
    # Jars and packets.
    ("Eggs", 12, {"": 1}, (6.50, 3.00, 4.00)),
    ("Plain flour", 1000, {"g": 1, "tsp": 3, "": 30}, (1.50, 0.75, 1.50)),
    ("Cornflour", 300, {"g": 1, "tsp": 3, "": 10}, (2.00, 1.00, 2.00)),
    ("Rice", 1000, {"g": 1, "": 300}, (2.50, 1.20, 2.00)),
    ("Spaghetti or rigatoni", 500, {"g": 1}, (1.50, 0.80, 1.50)),
    ("Panko breadcrumbs", 200, {"g": 1}, (3.00, 1.50, 3.00)),
    ("Chicken stock", 1000, {"ml": 1, "": 250}, (3.00, 1.20, 2.50)),
    ("Soy sauce", 500, {"ml": 1, "tsp": 5, "": 15}, (4.00, 1.50, 3.00)),
    ("Fish sauce", 300, {"ml": 1, "tsp": 5}, (3.50, 1.50, 3.00)),
    ("Oyster sauce", 500, {"ml": 1, "tsp": 5}, (4.00, 1.50, 3.50)),
    ("Sesame oil", 150, {"ml": 1, "tsp": 5}, (4.50, 2.00, 4.00)),
    ("Shaoxing wine", 500, {"ml": 1, "tsp": 5}, (5.00, 2.50, 4.00)),
    ("Chilli crisp", 210, {"tsp": 5, "": 15}, (5.50, 3.00, 4.50)),
    ("Worcestershire sauce", 250, {"ml": 1, "tsp": 5}, (4.00, 1.50, 3.50)),
    ("Ketchup", 500, {"ml": 1, "tsp": 5}, (3.50, 1.80, 2.50)),
    ("Tomato sauce", 500, {"ml": 1, "tsp": 5, "": 30}, (3.00, 1.20, 2.50)),
    ("Sesame seeds", 100, {"tsp": 3, "": 10}, (3.00, 1.20, 3.00)),
] + [(name,) + SPICE_JAR for name in ("Paprika", "Smoked paprika", "Cayenne pepper", "Italian seasoning", "Dried oregano",
                                       "Cumin", "Curry powder", "Garlic powder", "Onion powder", "Chilli flakes",
                                       "Ground coriander")]

# Patterns shared by the leave-out groups and the diets below.
MEAT_RX = (r"chicken stock|chicken|beef|steak|pork|bacon|guanciale|nduja|\bham\b|kabana|sausage|lamb|duck|dripping|"
           r"meat pies|dumplings|ramyun|jelly|gelatine")
PORK_RX = r"pork|bacon|guanciale|nduja|\bham\b|kabana|(?<!beef )sausage|dumplings|jelly|gelatine"
SHELLFISH_RX = r"oyster sauce|prawn|shrimp|sambal belacan|crab|mussel|laksa paste|curry paste"
DAIRY_RX = (r"(?<!peanut )\bbutter\b|cream|(?<!coconut )milk|cheese|cheddar|feta|mozzarella|parmesan|pecorino|paneer|"
            r"yoghurt|naan|ravioli|caesar dressing|custard|pizza|korma|flake chocolate")
ALCOHOL_RX = r"wine(?! vinegar)|sake|mirin|cointreau|marnier"
# "Leave out" choices on the week plans page, matched (ignoring case) against each
# ingredient's shopping name; "#tag" matches a recipe tag instead. Jars and packets are
# matched on what they usually contain (curry paste on shrimp paste, oyster sauce on wheat
# and soy), so the page also tells readers to check labels.
AVOID = (
    ("Gluten", r"^(plain|self-raising|bread|tipo 00) flour$|\bbread\b|loaves|naan|shokupan|baguette|panko|spaghetti|fettuccine|"
               r"risoni|cavatappi|fusilli|fileja|ravioli|lasagne|egg noodles|ramen|ramyun|wrappers|soy sauce|"
               r"oyster sauce|golden curry|worcestershire|stock cubes|stock powder|gravox|shaoxing|taco kit|jam rolls|"
               r"tonkatsu sauce|black vinegar|crumbed|schnitzel|pies|dumplings|pizza|wraps|burger buns|vegie burger"),
    ("Dairy", DAIRY_RX),
    ("Eggs", r"\beggs?\b|mayonnaise|egg noodles|ravioli|lasagne sheets|caesar dressing|coleslaw|tartare|schnitzel|"
             r"wonton|thousand island"),
    ("Peanuts", r"peanut"),
    ("Tree nuts", r"cashew|pine nut|almond|walnut|pecan|pistachio|hazelnut|pesto"),
    ("Sesame", r"sesame|tahini|hummus|falafel|shichimi"),
    ("Soy", r"\bsoy\b|golden curry|chilli crisp|tofu|miso|oyster sauce|ramyun|dumplings|vegie burger"),
    ("Fish", r"fish|snapper|salmon|worcestershire|caesar dressing|dashi|anchov"),
    ("Shellfish", SHELLFISH_RX),
    ("Meat", MEAT_RX),
    ("Pork", PORK_RX),
    ("Beef", r"beef|ramyun|meat pies"),
    ("Alcohol", ALCOHOL_RX),
    ("Spicy food", "#spicy"),
)

# The leave-out groups above that are food allergens: recipe pages and the book list the ones a
# recipe's main ingredients match ("Contains gluten, dairy and eggs"), so fix a miss in AVOID.
ALLERGENS = ("Gluten", "Dairy", "Eggs", "Peanuts", "Tree nuts", "Sesame", "Soy", "Fish", "Shellfish")

# Swaps that keep a dinner in a plan when something in it is left out: (leave-out group,
# shopping name pattern, what to use instead, and optionally the only dinners it works in).
# A dinner stays if every ingredient it has from a left-out group has a swap, and the plan
# card says which swaps to make; an empty "instead" means just leave it out. A dish built on the ingredient (eggs in carbonara, chicken
# in a curry) has no swap, so it drops out instead.
SWAPS = (
    ("Gluten", r"^(dark )?soy sauce$", "tamari (gluten-free soy sauce)"),
    ("Gluten", r"spaghetti|fettuccine|fusilli|cavatappi|fileja", "gluten-free pasta"),
    ("Gluten", r"^plain flour$", "gluten-free plain flour"),
    ("Gluten", r"panko", "gluten-free breadcrumbs"),
    ("Gluten", r"^bread$", "gluten-free bread"),
    ("Gluten", r"bread rolls|burger buns", "gluten-free rolls"),
    ("Gluten", r"^wraps$", "gluten-free wraps"),
    ("Gluten", r"oyster sauce", "gluten-free oyster sauce"),
    ("Gluten", r"worcestershire", "gluten-free Worcestershire sauce"),
    ("Gluten", r"stock cubes|stock powder", "gluten-free stock"),
    ("Gluten", r"egg noodles", "rice noodles"),
    ("Gluten", r"shaoxing", "dry sherry"),
    ("Gluten", r"black vinegar", "rice vinegar"),
    ("Gluten", r"crumbed fish", "gluten-free crumbed fish"),
    ("Gluten", r"frozen pizzas", "gluten-free frozen pizzas"),
    ("Gluten", r"naan", "extra rice (skip the naan)"),
    ("Dairy", r"^butter$", "dairy-free spread"),
    ("Dairy", r"thickened cream", "dairy-free cooking cream"),
    ("Dairy", r"^milk$", "oat milk"),
    ("Dairy", r"parmesan|pecorino", "dairy-free parmesan"),
    ("Dairy", r"grated cheese|mozzarella", "dairy-free grated cheese"),
    ("Dairy", r"cheese slices", "dairy-free cheese slices"),
    ("Dairy", r"sour cream|greek yoghurt", "coconut yoghurt"),
    ("Dairy", r"caesar dressing", "a dairy-free Caesar dressing"),
    ("Dairy", r"naan", "extra rice (skip the naan)"),
    ("Eggs", r"mayonnaise", "egg-free mayonnaise"),
    ("Eggs", r"tartare", "egg-free tartare sauce"),
    ("Eggs", r"egg noodles", "rice noodles"),
    ("Eggs", r"coleslaw", "coleslaw with an egg-free dressing"),
    ("Eggs", r"^eggs$", "", ("Caesar Salad", "Chilli Oil Noodles", "Vegie Fried Rice")),
    ("Eggs", r"caesar dressing", "an egg-free Caesar dressing"),
    ("Peanuts", r"peanut oil", "neutral oil"),
    ("Peanuts", r"roasted peanuts", ""),
    ("Sesame", r"sesame seeds", ""),
    ("Sesame", r"sesame oil", "neutral oil"),
    ("Soy", r"^(dark )?soy sauce$", "coconut aminos"),
    ("Soy", r"chilli crisp", "a soy-free chilli oil (check the label)"),
    ("Soy", r"oyster sauce", "a soy-free oyster sauce (check the label)"),
    ("Fish", r"fish sauce", "vegan fish sauce"),
    ("Fish", r"worcestershire", "vegan Worcestershire sauce"),
    ("Fish", r"caesar dressing", "an anchovy-free Caesar dressing"),
    ("Fish", r"dashi", "mushroom stock powder"),
    ("Shellfish", r"oyster sauce", "vegetarian stir-fry sauce"),
    ("Shellfish", r"curry paste", "a shrimp-free curry paste (check the label)"),
    ("Meat", r"chicken stock|beef stock", "vegetable stock"),
    ("Pork", r"pork mince", "chicken mince"),
    ("Pork", r"pork loin steaks", "chicken thigh fillets"),
    ("Pork", r"streaky bacon|guanciale", "turkey bacon"),
    ("Pork", r"pork sausages", "beef sausages"),
    ("Pork", r"frozen dumplings", "frozen chicken dumplings"),
    ("Beef", r"beef stock", "vegetable stock"),
    ("Beef", r"beef mince", "lamb mince"),
    ("Beef", r"beef dripping", "neutral oil"),
    ("Beef", r"beef sausages", "chicken sausages"),
    ("Beef", r"meat pies", "frozen chicken pies"),
    ("Alcohol", r"shaoxing|cooking sake|red wine", "the same amount of chicken stock"),
    ("Alcohol", r"mirin", "rice vinegar with a pinch of sugar"),
)

# Diets on the week plans page. "tags": a dinner must carry one of these tags; "groups":
# the leave-out groups it applies (with their swaps); "apart": no dinner with ingredients
# matching both of the first two patterns (meat with dairy) unless the second can all be
# swapped using the group named third. Kosher- and halal-style can only go by ingredients, not
# how the meat was slaughtered or certified, so the page says to buy certified meat.
DIETS = (
    ("Vegetarian", {"tags": ["vegetarian", "vegan"]}),
    ("Vegan", {"tags": ["vegan"]}),
    ("Pescatarian", {"groups": ["Meat"]}),
    ("Kosher-style", {"groups": ["Pork", "Shellfish"], "apart": [MEAT_RX + r"|stock cubes", DAIRY_RX, "Dairy"]}),
    ("Halal-style", {"groups": ["Pork", "Alcohol"]}),
)

# How many days the most perishable fresh food keeps once bought, so a plan's dinners are
# listed in the order to cook them (soonest first) instead of on set days. Matched against
# shopping names, first match wins; anything else (frozen, tins, hard veg) keeps a week.
KEEPS = (
    (r"^(salmon fillets|whole snapper|prawns|fish fillets)$|mince$|^bean sprouts$", 2),
    (r"^chicken (thighs|breasts|wings)$|^whole chicken$|sausages$|schnitzels$|^hot roast chicken$", 3),
    (r"steak|^pork loin|^duck breasts$|^(coriander|mint|parsley|basil|baby spinach|salad mix|cos lettuce|"
     r"asparagus|bok choy|falafel|avocados)$", 4),
)
KEEPS_DEFAULT = 7
