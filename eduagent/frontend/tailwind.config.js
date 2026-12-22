const token = (name) => `rgb(var(--${name}) / <alpha-value>)`;

/** Colours are tokens in globals.css, so light and dark share the same class names. */
module.exports = {
  darkMode: "class",
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        page: token("page"),
        card: token("card"),
        sunk: token("sunk"),
        line: token("line"),
        ink: token("ink"),
        soft: token("soft"),
        fern: token("fern"),
        "on-fern": token("on-fern"),
        marigold: token("marigold"),
        "marigold-ink": token("marigold-ink"),
        brick: token("brick"),
      },
      fontFamily: {
        sans: ['"Figtree Variable"', "system-ui", "sans-serif"],
        display: ['"Bricolage Grotesque Variable"', "system-ui", "sans-serif"],
      },
    },
  },
};
