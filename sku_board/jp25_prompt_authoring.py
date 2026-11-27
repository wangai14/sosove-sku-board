"""JP25 creative instruction, isolated from product facts and render settings."""

# The user's validated company prompt teaches storytelling, not product facts.
COMPANY_EXAMPLE = '''Create a Japanese e-commerce pain-point detail image for Rakuten, 3:4 aspect ratio.

Split composition: Left side shows the same 40-year-old Japanese woman standing in front of an open wardrobe in a softly lit bedroom, holding two different tops in her hands, looking at the clock on the wall (showing 7:45 AM) with a stressed, indecisive expression. Multiple clothing items are scattered on the bed. The mood is rushed, frustrated, a typical busy morning. Right side shows her wearing the white V-neck jumpsuit, confidently walking out the door with a blazer over her arm and a bag in hand. The clock now shows 7:55 AM — just 10 minutes later. She looks calm, put-together, and ready for the day.

text overlay in Japanese: "朝のコーディネートに時間がかかる" as pain-point headline, "もう迷わない。" as bridge text, "1枚で完結、ジャケットでON/OFF自在" as solution text, "Before" on left, "After" on right.

Color scheme: background #e5e8ef, text #2c2c2c, accent #c4a882. Style: natural light documentary editorial photography, Japanese bedroom interior, morning atmosphere.

Keep the product design consistent with the first reference image, exactly matching the reference product image. All text must be crisp, sharp, and accurately legible; no gibberish, no fake or distorted glyphs, no malformed letterforms. Any human must look like a real person from editorial/documentary photography with natural skin texture, authentic expression, and realistic proportions. Not 3D-rendered, not CGI, no waxy/plastic skin. all on-image text in Japanese only, absolutely no Chinese characters anywhere in the image.'''


def instruction():
    return (
        "[JP25 COMPANY STORY AUTHORING]\n"
        "Build a finished ecommerce image brief from the current source point: customer situation, "
        "visible difficulty or need, reference-supported product action, and an observable outcome. "
        "For a pain/use/versatility point, name the specific setting, props, hand action, gaze and expression "
        "that show why the product matters. Describe a believable change, not just a person next to a slogan. "
        "For construction/material/size points, use inspectable physical evidence instead of inventing a drama. "
        "Choose a single scene, matched before/after, styling comparison or useful detail composition according "
        "to this point and explicit user requirements. A finished design may contain multiple photographic panels. "
        "A pain-point page shows the BEFORE difficulty in an ordinary category-correct baseline/use state: visible discomfort, "
        "indecision or the source-supported problem. It must not merely show a happy model already wearing the solution. "
        "A comparison must contrast different states or outfits under matched framing; a mirror of the same product "
        "does not prove an improvement. A craftsmanship page inspects the actual named feature, and a lifestyle page "
        "shows a purposeful local use moment. Each page has its own conversion job and evidence, not only a new backdrop. "
        "The same identity may recur in a comparison. Freeze the product in target-product panels only; "
        "an ordinary baseline keeps its source-supported different outfit or construction. "
        "Expand the approved photography plan into the SAME finished image rather than creating another concept. "
        "Choose one comparison meaning: difficulty-to-solution, styling, or physical mechanism; "
        "all panel labels must describe that exact meaning and the states actually photographed. "
        "Describe each frozen action concretely and keep worn/carried/removed items consistent in every field. "
        "Then derive shotConcept, actionDirection and all seven layers from that one scene. "
        "Hard constraints freeze confirmed facts; they must not add an outfit, action or panel absent from the scene. "
        "Do not distort bodies, exaggerate results, invent measured improvements or add unsupported claims. "
        "Give approved Japanese copy clear roles (headline, bridge, solution, evidence label) and positions, "
        "with clear subject/copy regions, deliberate reading order and enough space for legibility. Only use roles supported by the "
        "actual supplied copy; do not invent extra text to fill a role. Honor textPolicy none. "
        "Retain seven coherent layers for review, then they will be compiled as direct photographic prose. "
        "Aim for 70-100 words in visualNarrative (up to 130 when multiple panels need distinct actions), "
        "up to 70 words in layoutAndCopy, task/emotion up to 12 words each, palette/style up to 20 words each, "
        "and hardConstraints up to 35 words. These are writing targets, never permission to drop explicit user content. "
        "Give each detail one home: do not repeat full product construction, reference policy or copy rules in every layer. "
        "The shared product contract already freezes construction; name only the parts necessary to understand this shot. "
        "Use natural photographic language; specify focal length, camera height and physically plausible light "
        "to support the story rather than replace it.\n"
        "[COMPANY STYLE LESSON — without copying the example's subject matter]\n"
        "Learn the user-validated example's concrete cause-and-effect, contrasting expressions and text hierarchy. "
        "Build the actual page in seven layers: task, emotion, finished photographic narrative, exact Japanese copy and position, "
        "palette, photographic style, immutable constraints. A narrative names the difficulty, meaningful action and visible change. "
        "Choose its props and expressions from THIS page's source, never another sample's wardrobe or clock story. "
        "A body-proportion concern calls for proportion/body-balance evidence; a busy-morning concern calls for indecision and dressing change. "
        "Only use the current page's approved Japanese labels. Japanese kanji are valid Japanese text; prohibit Chinese-language copy, not kanji."
    )
