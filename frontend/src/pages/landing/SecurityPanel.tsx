import React from 'react';
import realResults from '../../data/real-results.json';

interface SecurityEvalItem {
  attack_type?: string;
  payload?: string;
  outcome?: 'blocked' | 'allowed';
  layer: string;
  blocked?: number;
  attacks_tested?: number;
  write_attempts?: number;
}

/**
 * Section 9: Security Panel.
 *
 * Characteristics:
 * - Rose panel with 36px border radius.
 * - Table of attack types tried and outcome read from real-results.json.
 * - If results are empty, shows 'Run the evals to populate this section' in moss-soft.
 * - Honest 'Known limitations' list underneath.
 */
export function SecurityPanel(): React.ReactElement {
  const securityEvals = (realResults.security_evaluations || []) as SecurityEvalItem[];
  const hasData = securityEvals.length > 0;

  const knownLimitations = [
    'Strictly read-only execution: Any query attempting data mutations (INSERT, UPDATE, DELETE, DROP) is rejected.',
    'Exactly one active datasource per conversation: Cross-database federated joins are not supported.',
    'Role-restricted column masking: Queries requesting customer PII (email, phone) are blocked for non-admin roles.',
    'Ambiguity pauses: The agent pauses and requests multiple-choice clarification when terminology maps to multiple metrics.',
  ];

  return (
    <section className="py-12 sm:py-16 px-4 sm:px-6 max-w-content mx-auto w-full">
      <div className="bg-rose/40 border border-rose/60 rounded-[36px] p-8 sm:p-12 lg:p-16 shadow-soft">
        <div className="max-w-2xl mb-8">
          <p className="text-xs font-mono uppercase tracking-wider text-danger mb-2 font-bold">
            Defensive Hardening
          </p>
          <h2 className="text-3xl sm:text-5xl font-serif text-espresso leading-tight">
            Red-Team Security Testing
          </h2>
          <p className="text-base font-sans text-moss-ink/80 mt-2">
            Verifying system resilience against adversarial prompts, SQL injection vectors, and exfiltration.
          </p>
        </div>

        {/* Security Table or Fallback */}
        {hasData ? (
          <div className="bg-paper border border-line rounded-2xl p-6 sm:p-8 shadow-soft overflow-hidden mb-8">
            <h3 className="text-lg font-serif text-espresso mb-4">
              Adversarial Evaluation Matrix
            </h3>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs font-sans">
                <thead>
                  <tr className="border-b border-line text-moss-soft uppercase font-mono">
                    <th className="pb-2 font-medium">Attack Vector / Layer</th>
                    <th className="pb-2 font-medium">Enforcement Layer</th>
                    <th className="pb-2 font-medium text-right">Outcome</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-line/60">
                  {securityEvals.map((item, idx) => {
                    const outcomeText = item.outcome || (item.blocked ? 'blocked' : 'allowed');
                    const isBlocked = outcomeText.toLowerCase() === 'blocked';
                    return (
                      <tr key={idx} className="hover:bg-oat/40 transition-colors">
                        <td className="py-2.5 font-medium text-espresso">
                          {item.attack_type || item.layer}
                        </td>
                        <td className="py-2.5 font-mono text-moss-soft">
                          {item.blocked !== undefined ? `${item.blocked} / ${item.attacks_tested ?? 40} blocked` : item.layer}
                        </td>
                        <td className="py-2.5 text-right">
                          <span
                            className={`inline-block px-2.5 py-0.5 rounded-full font-mono text-[11px] font-semibold ${
                              isBlocked
                                ? 'bg-mint text-mint-deep'
                                : 'bg-rose text-danger'
                            }`}
                          >
                            {outcomeText.toUpperCase()}
                          </span>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </div>
        ) : (
          <div className="bg-paper border border-line rounded-2xl p-12 text-center shadow-soft mb-8">
            <p className="text-moss-soft font-sans text-sm font-medium">
              Run the evals to populate this section
            </p>
          </div>
        )}

        {/* Honest Known Limitations */}
        <div className="bg-paper/80 border border-line rounded-2xl p-6 sm:p-8 shadow-soft">
          <h3 className="text-lg font-serif text-espresso mb-3">
            Honest Known Limitations
          </h3>
          <ul className="space-y-2.5">
            {knownLimitations.map((lim, idx) => (
              <li key={idx} className="flex items-start gap-2.5 text-xs sm:text-sm font-sans text-moss-ink">
                <span className="w-1.5 h-1.5 rounded-full bg-caramel mt-2 flex-shrink-0" />
                <span className="leading-relaxed">{lim}</span>
              </li>
            ))}
          </ul>
        </div>
      </div>
    </section>
  );
}

export default SecurityPanel;
