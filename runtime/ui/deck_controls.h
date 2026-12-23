// SPDX-License-Identifier: MIT
#pragma once

#include "imgui.h"
#include <algorithm>
#include <cfloat>

extern "C" {
#include "ui_text.h"
}

// Physical button positions. The host settings use south/east for confirm/cancel
// independently of the player's gameplay bindings.
inline void draw_deck_controls(float scale) {
    const float width = std::min(ImGui::GetContentRegionAvail().x, 540.f * scale);
    if (width <= 0.f) return;
    const float unit = width / 540.f;
    const ImVec2 origin = ImGui::GetCursorScreenPos();
    ImDrawList *draw = ImGui::GetWindowDrawList();
    const ImU32 body = IM_COL32(44, 54, 67, 255);
    const ImU32 surface = IM_COL32(21, 29, 38, 255);
    const ImU32 outline = IM_COL32(138, 156, 173, 255);
    const ImU32 text = ImGui::GetColorU32(ImGuiCol_Text);
    const ImU32 confirm = IM_COL32(116, 219, 194, 255);
    const ImU32 cancel = IM_COL32(255, 180, 119, 255);
    auto point = [=](float x, float y) { return ImVec2(origin.x + x * unit, origin.y + y * unit); };
    auto rect = [&](float x, float y, float w, float h, float rounding, ImU32 color) {
        draw->AddRectFilled(point(x, y), point(x + w, y + h), color, rounding * unit);
    };
    auto border = [&](float x, float y, float w, float h, float rounding, ImU32 color) {
        draw->AddRect(point(x, y), point(x + w, y + h), color, rounding * unit, 0, 1.5f * unit);
    };
    auto label = [&](float x, float y, float size, ImU32 color, const char *name) {
        ImFont *font = ImGui::GetFont();
        const ImVec2 extent = font->CalcTextSizeA(size * unit, FLT_MAX, 0, name);
        ImVec2 center = point(x, y);
        draw->AddText(font, size * unit, ImVec2(center.x - extent.x / 2, center.y - extent.y / 2), color, name);
    };
    auto stick = [&](float x, float y) {
        draw->AddCircleFilled(point(x, y), 15 * unit, surface);
        draw->AddCircle(point(x, y), 15 * unit, outline, 0, 1.5f * unit);
        draw->AddCircle(point(x, y), 10 * unit, outline, 0, unit);
    };
    auto button = [&](float x, float y, const char *name, ImU32 color) {
        draw->AddCircleFilled(point(x, y), 9 * unit, surface);
        draw->AddCircle(point(x, y), 9 * unit, color, 0, 1.5f * unit);
        label(x, y, 15, color, name);
    };

    rect(15, 6, 84, 37, 13, surface);
    rect(441, 6, 84, 37, 13, surface);
    border(15, 6, 84, 37, 13, outline);
    border(441, 6, 84, 37, 13, outline);
    label(56, 16, 15, text, "L2");
    label(484, 16, 15, text, "R2");
    rect(4, 27, 532, 186, 36, body);
    border(4, 27, 532, 186, 36, outline);
    label(45, 39, 15, text, "L1");
    label(495, 39, 15, text, "R1");

    rect(133, 38, 274, 159, 12, surface);
    border(133, 38, 274, 159, 12, outline);
    rect(144, 49, 252, 137, 5, IM_COL32(10, 16, 22, 255));
    label(270, 117, 19, text, "Steam Deck");
    rect(24, 70, 28, 8, 2, text);
    rect(34, 60, 8, 28, 2, text);
    stick(93, 76);
    stick(447, 76);
    rect(56, 106, 52, 48, 7, surface);
    rect(432, 106, 52, 48, 7, surface);
    border(56, 106, 52, 48, 7, outline);
    border(432, 106, 52, 48, 7, outline);
    for (int i = 0; i < 4; i++) {
        rect(67, 166.f + 4 * i, 30, 1.5f, 0, outline);
        rect(443, 166.f + 4 * i, 30, 1.5f, 0, outline);
    }
    button(491, 59, "Y", outline);
    button(475, 75, "X", outline);
    button(507, 75, "B", cancel);
    button(491, 91, "A", confirm);
    // The Deck's view (two overlapping squares, top left) and menu (three lines, top right) buttons, between the
    // sticks and the face buttons where the hardware puts them. Matches the physical Deck: view left, menu right.
    rect(113, 62, 16, 16, 4, surface);
    border(113, 62, 16, 16, 4, outline);
    draw->AddRect(point(116, 65), point(123, 72), outline, 1 * unit, 0, 1 * unit);
    draw->AddRect(point(119, 68), point(126, 75), outline, 1 * unit, 0, 1 * unit);
    rect(411, 62, 16, 16, 4, surface);
    border(411, 62, 16, 16, 4, outline);
    for (int i = 0; i < 3; i++) rect(414.5f, 66 + 4 * i, 9, 1.5f, 0, text);

    ImGui::Dummy(ImVec2(width, 222 * unit));
    ImGui::TextColored(ImGui::ColorConvertU32ToFloat4(confirm), "A  %s", menu_text(UI_SWKBD_OK));
    ImGui::SameLine(0, 18 * scale);
    ImGui::TextColored(ImGui::ColorConvertU32ToFloat4(cancel), "B  %s", menu_text(UI_SWKBD_CANCEL));
}
