#include "sct2_cheats_tab.h"

#include "sct2_cheats.h"

#include "bozo/app/settings_tabs.h"

#include <imgui.h>

#include <cstdlib>

namespace sct2
{
    namespace
    {
        void launchValue(const char *variable)
        {
            const char *value = std::getenv(variable);
            if (value && *value)
            {
                ImGui::SameLine();
                ImGui::TextDisabled("(%s=%s at launch)", variable, value);
            }
        }

        void draw()
        {
            const bool match = cheats::inMatch();
            ImGui::TextDisabled(match ? "In a match: changes apply at once."
                                      : "They act in a match. Not saved: off at each launch unless an SCT2_ variable "
                                        "turns one on.");
            int to = static_cast<int>(cheats::pointsTo());
            ImGui::TextUnformatted("Every point goes to");
            ImGui::SameLine(180.0f);
            bool changed = ImGui::RadioButton("As played", &to, 0);
            ImGui::SameLine();
            changed |= ImGui::RadioButton("1P", &to, 1);
            ImGui::SameLine();
            changed |= ImGui::RadioButton("2P", &to, 2);
            if (changed)
                cheats::setPointsTo(static_cast<uint32_t>(to));
            launchValue("SCT2_POINTS_TO");
            ImGui::TextDisabled("Whoever won the rally, the point is that side's: its games, sets and the match follow.");
            bool shortMatch = cheats::shortMatch();
            if (ImGui::Checkbox("Short matches", &shortMatch))
                cheats::setShortMatch(shortMatch);
            launchValue("SCT2_SHORT_MATCH");
            ImGui::TextDisabled("A match not yet started is played as one set of one game.");
            if (match)
                ImGui::Text("Set %u: games %u-%u, points %u-%u (1P-2P)", cheats::set() + 1, cheats::games(0),
                            cheats::games(1), cheats::points(0), cheats::points(1));
        }
    }

    void installCheatsTab() { bozo::app::ui::registerTab("Cheats", &draw); }
}
