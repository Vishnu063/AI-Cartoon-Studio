function scene(s, i) {
  const valid = (x, list, other) => (list.includes(x) ? x : other);
  return {
    person: valid(s.person, people, "Hero"),
    other: valid(s.other, people, "none"),
    speaker: valid(s.speaker, ["lead", "other", "narrator"], "lead"),
    reply: valid(s.reply, Object.keys(actions), "listen"),
    reaction: valid(s.reaction, moods, "curious"),
    action: valid(s.action, Object.keys(actions), "talk"),
    mood: valid(s.mood, moods, "serious"),
    place: valid(s.place, places, "street"),
    camera: valid(s.camera, cameras, cameras[i % 7]),
    sky: valid(s.sky, weather, "clear"),
    seed: Math.abs(parseInt(s.seed) || i + 1) % 10000,
    text: String(s.text || "")
      .trim()
      .slice(0, 400),
  };
}
function example(raw) {
  return raw
    .trim()
    .split("\n")
    .map((line, i) => {
      let [place, action, mood, text] = line.split("|");
      let other =
        i === 4
          ? "Adi"
          : i >= 8 && i <= 13
            ? "Asha"
            : i >= 15 && i < 21
              ? "Veena"
              : (i >= 25 && i <= 29) || i === 36 || i === 37
                ? "Ravi"
                : i === 34
                  ? "Asha"
                  : i >= 39 && i <= 42
                    ? "Vikram"
                    : i === 45
                      ? "Veena"
                      : i === 46
                        ? "Adi"
                        : "none";
      return scene(
        {
          place,
          action,
          mood,
          text,
          other,
          seed: places.indexOf(place) + 1,
          sky: i > 20 && i < 43 ? "midnight" : i < 6 ? "sunset" : "clear",
          speaker: [9, 10, 17, 20, 26, 27, 29].includes(i) ? "other" : "lead",
          reply: ["nod", "talk", "point", "listen", "question"][i % 5],
          reaction: mood,
        },
        i,
      );
    });
}
