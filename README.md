# The Field Kitchen

*Recipes from our family table.* A family cookbook to be printed one day.

**Read the book:** https://bullangus.github.io/the-field-kitchen/ (GitHub Pages, built from `docs/` on `main`). To print it, follow "Print the book" (`docs/book.html`) and choose Print, then Save as PDF.

## Contents

<!-- CONTENTS:START -->
### American
- **Baking:** [Chocolate Chip Cookies](recipes/American/Baking/chocolate-chip-cookies.md)
- **Chicken:** [Buffalo Wings](recipes/American/Chicken/buffalo-chicken-wings.md)
- **Pasta:** [Mac and Cheese](recipes/American/Pasta/mac-and-cheese.md)
- **Salads:** [Caesar Salad](recipes/American/Salads/caesar-salad.md)

### Australian
- **Pork:** [Maple Orange Glazed Ham](recipes/Australian/Pork/maple-orange-glazed-ham.md)
- **Salads:** [Honey Roast Pumpkin Salad](recipes/Australian/Salads/honey-roast-pumpkin-salad.md)
- **Seafood:** [Barbecued Snapper](recipes/Australian/Seafood/barbecued-whole-snapper.md), [Honey Glazed Salmon](recipes/Australian/Seafood/honey-glazed-salmon.md)
- **Sides:** [Christmas Stuffing](recipes/Australian/Sides/christmas-stuffing.md), [Nan's Christmas Pasta Salad](recipes/Australian/Sides/nans-christmas-pasta-salad.md)

### British
- **Beef:** [Cottage Pie](recipes/British/Beef/cottage-pie.md)
- **Chicken:** [Roast Chicken](recipes/British/Chicken/classic-roast-chicken.md)
- **Desserts:** [Trifle](recipes/British/Desserts/classic-trifle.md)
- **Pork:** [Toad in the Hole](recipes/British/Pork/toad-in-the-hole.md)
- **Potatoes:** [Baked Potato](recipes/British/Potatoes/baked-potato.md)
- **Sides:** [Duck Fat Potatoes](recipes/British/Sides/duck-fat-potatoes.md), [Gravy](recipes/British/Sides/gravy.md)

### Chinese
- **Beef:** [Mongolian Beef](recipes/Chinese/Beef/mongolian-beef.md)
- **Chicken:** [Dry Chilli Chicken](recipes/Chinese/Chicken/dry-chilli-chicken.md), [Salt & Pepper Wings](recipes/Chinese/Chicken/salt-and-pepper-wings.md)
- **Noodles:** [Chilli Bacon Noodles](recipes/Chinese/Noodles/crispy-chilli-bacon-noodles.md), [Chilli Oil Noodles](recipes/Chinese/Noodles/chilli-oil-noodles.md)
- **Pork:** [Dumpling Lasagna](recipes/Chinese/Pork/dumpling-lasagna.md)
- **Rice:** [Sambal Belacan Fried Rice](recipes/Chinese/Rice/sambal-belacan-fried-rice.md)

### Greek
- **Sides:** [Yoghurt Sauce](recipes/Greek/Sides/greek-yoghurt-sauce.md)

### Indian
- **Breads:** [Naan](recipes/Indian/Breads/simple-naan.md)
- **Sides:** [Raita](recipes/Indian/Sides/raita.md)

### Italian
- **Breads:** [Focaccia](recipes/Italian/Breads/focaccia.md)
- **Pasta:** ['Nduja Pasta](recipes/Italian/Pasta/nduja-pasta.md), [Carbonara](recipes/Italian/Pasta/carbonara.md), [Fettuccine Alfredo](recipes/Italian/Pasta/fettuccine-alfredo.md), [Lasagne](recipes/Italian/Pasta/lasagne.md), [Marry Me Chicken Risoni](recipes/Italian/Pasta/marry-me-chicken-risoni.md), [Spag Bol](recipes/Italian/Pasta/spag-bol.md)
- **Pork:** [Porchetta](recipes/Italian/Pork/crispy-porchetta.md)

### Japanese
- **Breads:** [Shokupan](recipes/Japanese/Breads/shokupan.md)
- **Chicken:** [Chicken Nanban](recipes/Japanese/Chicken/chicken-nanban.md), [Karaage](recipes/Japanese/Chicken/karaage.md), [Katsu Curry](recipes/Japanese/Chicken/katsu-curry.md), [Tebasaki Wings](recipes/Japanese/Chicken/nagoya-chicken-wings.md)
- **Eggs:** [Egg Sando](recipes/Japanese/Eggs/egg-sando.md), [Ramen Eggs](recipes/Japanese/Eggs/ramen-egg.md)
- **Pork:** [Tonkatsu](recipes/Japanese/Pork/tonkatsu.md)
- **Sides:** [Shredded Cabbage](recipes/Japanese/Sides/shredded-cabbage.md)
- **Sushi:** [Chicken Avocado Nigiri](recipes/Japanese/Sushi/chicken-avocado-nigiri.md), [Salmon Aburi](recipes/Japanese/Sushi/salmon-aburi.md), [Salmon Nigiri](recipes/Japanese/Sushi/salmon-nigiri.md), [Sushi Rice](recipes/Japanese/Sushi/sushi-rice.md)

### Mexican
- **Beef:** [Carne Asada Tacos](recipes/Mexican/Beef/carne-asada-tacos.md), [Chilli Con Carne](recipes/Mexican/Beef/chilli-con-carne.md)

### South African
- **Chicken:** [Bunny Chow](recipes/South African/Chicken/bunny-chow.md)
- **Duck:** [Yvette's Duck Curry](recipes/South African/Duck/yvettes-duck-curry.md)
- **Sides:** [Onion & Tomato Relish](recipes/South African/Sides/chunky-onion-and-tomato-relish.md)

### Spanish
- **Chicken:** [Chicken & White Bean Stew](recipes/Spanish/Chicken/chicken-and-white-bean-stew.md)

### Thai
- **Beef:** [Thai Beef Salad](recipes/Thai/Beef/thai-beef-salad.md)
- **Chicken:** [Satay Chicken](recipes/Thai/Chicken/satay-chicken.md), [Yellow Curry](recipes/Thai/Chicken/yellow-curry.md)

_57 recipes._
<!-- CONTENTS:END -->

## How it's organised

```
recipes/
  <Cuisine>/
    <Style of dish>/
      <recipe-name>.md
basics/
  <name>.md      supermarket shortcuts (jar butter chicken, a taco kit): website and week plans only
```

Each recipe is one Markdown file using [templates/recipe.md](templates/recipe.md). To add a photo, drop it in [photos/](photos/README.md) named after the recipe file (e.g. `photos/lasagne.jpg`). `python build.py` regenerates the contents above and the whole website in `docs/` (one page per cuisine and recipe, plus the printable `book.html`). Don't edit either of those by hand.

## Upvotes and comments

Recipe pages can show an upvote button and comments, stored in a free [Supabase](https://supabase.com) project. To turn them on:

1. Create a Supabase project, open its SQL Editor, paste in [supabase/setup.sql](supabase/setup.sql) and run it.
2. From the project's Connect dialog (or Settings, API Keys), copy the Project URL and the publishable key into `FEEDBACK_URL` and `FEEDBACK_KEY` at the top of `build.py`, then rebuild and push.

New comments wait for approval: in the Table Editor, open `recipe_comments` and tick `approved` to show one, or delete the row.
