const STARTERS = [
  "Give me 5 fresh post ideas for next week, each with a short reason.",
  "Look at next week's events. How can we work with them and invite people to stop by before or after?",
  "Suggest ways to celebrate Asian culture and give back to the Pittsburgh community this season.",
  "Plan the week of Nov 16",
  "Plan the week of Dec 8 - finals week",
  "Winter break, students gone",
  "Make a BOGO post",
  "Check this draft: Our matcha latte is the healthiest drink in Oakland - it boosts your immunity and burns fat!!! Way better than the boba place down the street. Only $2 today!",
];

const LABELS = ["5 post ideas", "Event tie-ins", "Culture and community", "Week of Nov 16", "Finals week (Dec 8)", "Winter break", "Make a BOGO post", "Check an off-brand draft"];

export default function StarterPrompts({ disabled, onPick }: { disabled: boolean; onPick: (text: string) => void }) {
  return (
    <div className="flex flex-wrap gap-2">
      {STARTERS.map((text, i) => (
        <button
          key={text}
          type="button"
          title={text}
          disabled={disabled}
          onClick={() => onPick(text)}
          className="rounded-full border border-boba-200 bg-boba-50 px-3 py-1 text-sm text-boba-700 hover:bg-boba-100 disabled:opacity-40"
        >
          {LABELS[i]}
        </button>
      ))}
    </div>
  );
}
