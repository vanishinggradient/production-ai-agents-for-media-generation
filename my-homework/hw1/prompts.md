# Prompts: personalized kids story card

Ten prompts for one run on the Sana Endpoint (`nb-first-generation-local.ipynb`).
Same character, same art style, a different scene and wish each.

Fixed in every line (this is what carries the character between cards):

- Character: "a small red fox with round spectacles and a long green scarf"
- Style: "Whimsical children's-book illustration, warm gouache colors, soft light"
- Guard: "No humans, no other characters, no text, no letters, no logos"

Kids and wishes are the first 10 rows of `01-consistent-media-generation-on-serverless-gpus/assets/kids.csv`.

| Line | Kid | Age | Wish |
|---|---|---|---|
| 1 | Emma | 7 | a telescope |
| 2 | Lucas | 5 | a wooden train set |
| 3 | Noah | 9 | a robot kit |
| 4 | Sofia | 6 | a paint set |
| 5 | Mika | 8 | a microscope |
| 6 | Aino | 4 | a plush reindeer |
| 7 | Oliver | 10 | a soccer ball |
| 8 | Freya | 7 | ice skates |
| 9 | Leo | 6 | building blocks |
| 10 | Isla | 8 | a storybook |

Paste one line per run. The notebook takes a single `prompt` string.

```text
Whimsical children's-book illustration, warm gouache colors, soft light. A small red fox with round spectacles and a long green scarf stands on a snowy hilltop at night, one paw on a brass telescope pointed at a sky full of stars and a single shooting star, two fir trees and a wrapped present beside it. No humans, no other characters, no text, no letters, no logos.
Whimsical children's-book illustration, warm gouache colors, soft light. A small red fox with round spectacles and a long green scarf crouches beside a wooden toy train that curls around a snow-covered hill, tiny lanterns on each carriage and a gingerbread station roof behind it. No humans, no other characters, no text, no letters, no logos.
Whimsical children's-book illustration, warm gouache colors, soft light. A small red fox with round spectacles and a long green scarf sits at a workbench in a bright attic workshop, a half-built toy robot with friendly eyes and loose bolts in front of it, snow falling past the round window. No humans, no other characters, no text, no letters, no logos.
Whimsical children's-book illustration, warm gouache colors, soft light. A small red fox with round spectacles and a long green scarf sits by a frosted window with a paint set open at its feet, brushes in a jam jar and a half-painted snowman on the easel. No humans, no other characters, no text, no letters, no logos.
Whimsical children's-book illustration, warm gouache colors, soft light. A small red fox with round spectacles and a long green scarf peers into a microscope on a wooden desk, a glass jar of snowflakes and a magnifying glass beside it, moonlight through the skylight. No humans, no other characters, no text, no letters, no logos.
Whimsical children's-book illustration, warm gouache colors, soft light. A small red fox with round spectacles and a long green scarf sits in a nursery corner beside a plush reindeer on a patchwork quilt, paper stars hanging on strings and a warm lamp glowing. No humans, no other characters, no text, no letters, no logos.
Whimsical children's-book illustration, warm gouache colors, soft light. A small red fox with round spectacles and a long green scarf kicks a soccer ball across a frozen pond, a goal made of bare branches at the far end and skate marks across the ice. No humans, no other characters, no text, no letters, no logos.
Whimsical children's-book illustration, warm gouache colors, soft light. A small red fox with round spectacles and a long green scarf laces a pair of ice skates hanging from a frosted branch, paper lanterns strung along the shore of a frozen lake at dusk. No humans, no other characters, no text, no letters, no logos.
Whimsical children's-book illustration, warm gouache colors, soft light. A small red fox with round spectacles and a long green scarf stacks a tower of wooden building blocks shaped like a castle on a playroom floor, snow falling outside the window and knitted stockings on the mantel. No humans, no other characters, no text, no letters, no logos.
Whimsical children's-book illustration, warm gouache colors, soft light. A small red fox with round spectacles and a long green scarf reads a glowing open storybook inside a blanket fort, a mug of cocoa and a string of fairy lights beside it. No humans, no other characters, no text, no letters, no logos.
```

Two things to expect, from lesson 02:

- A prompt describes the character, it doesn't lock it. Some cards will drift (scarf colour, spectacle shape, fur tone). That drift is the honest result of this homework and the reason Module 2 adds a judge.
- Sana can't spell, so the kid's name and the greeting go on the card in Pillow, not in the prompt. That's the card step in lesson 05's pipeline.
