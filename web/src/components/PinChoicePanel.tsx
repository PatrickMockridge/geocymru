// SPDX-FileCopyrightText: 2025-2026 Patrick Mockridge
// SPDX-License-Identifier: AGPL-3.0-or-later

import { featureKindLabel } from '../interaction/labels';
import type { PinChoice } from '../interaction/model';

interface PinChoicePanelProps {
  choices: readonly PinChoice[];
  onChoose: (choice: PinChoice) => void;
  onClose: () => void;
}

export function PinChoicePanel({ choices, onChoose, onClose }: PinChoicePanelProps) {
  return (
    <section className="detail pin-choice-panel">
      <button
        className="icon-button detail-close"
        onClick={onClose}
        aria-label="Close record list"
        data-control="panel.close"
      >
        ×
      </button>
      <p className="eyebrow">Records at this point</p>
      <h2>
        {choices.length} record{choices.length === 1 ? '' : 's'} at this location
      </h2>
      <ul className="pin-choice-list">
        {choices.map((choice) => (
          <li key={choice.key}>
            <button
              className="pin-choice"
              data-control="panel.choose-pin"
              onClick={() => onChoose(choice)}
            >
              <strong>{choice.label}</strong>
              <small>
                {featureKindLabel(choice.kind)}
                {choice.subtitle ? ` · ${choice.subtitle}` : ''}
              </small>
              <code>{choice.key}</code>
            </button>
          </li>
        ))}
      </ul>
    </section>
  );
}
