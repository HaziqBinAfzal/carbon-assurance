
import type { VerificationResult } from './api'

export function energyNarrative(r: VerificationResult) {
  if (![
    'scope1_natural_gas_verification',
    'scope2_electricity_verification'
  ].includes(r.workflow)) return null

  const calculated = Number(r.calculated_tco2e)
  const reported = Number(r.reported_tco2e)
  const difference = Number(r.difference_tco2e)
  const quantity = Number(r.quantity_kwh)
  const factor = Number(r.factor_kg_co2e_per_kwh)

  if ([
    r.calculated_tco2e,
    r.reported_tco2e,
    r.difference_tco2e,
    r.quantity_kwh,
    r.factor_kg_co2e_per_kwh
  ].some(v => v === null || v === undefined || v === ''))
    return null

  if (![calculated, reported, difference, quantity, factor]
    .every(Number.isFinite)) return null

  if (calculated < 0 || reported < 0 ||
      quantity < 0 || factor < 0) return null

  const percentage = calculated > 0
    ? Math.abs(difference / calculated * 100)
    : null

  const fmt = (n: number) => n.toLocaleString('en-US', {
    maximumFractionDigits: 6
  })

  const direction = difference > 0
    ? 'understatement'
    : difference < 0
    ? 'overstatement'
    : 'consistent'

  const explanation = difference === 0
    ? 'The reported emissions agree with the calculated emissions using the supplied inputs.'
    : `The reported emissions are ${fmt(Math.abs(difference))} tCO₂e ${
        difference > 0 ? 'lower' : 'higher'
      } than the calculated amount.${
        percentage !== null
          ? ` This represents a ${fmt(percentage)}% ${direction} relative to the calculated emissions.`
          : ''
      }`

  return {
    calculated,
    reported,
    percentage,
    direction,
    formula: `${fmt(quantity)} kWh × ${fmt(factor)} kg CO₂e/kWh ÷ 1,000 = ${fmt(calculated)} tCO₂e`,
    explanation,
    implication: difference === 0
      ? 'The calculation is consistent, but the underlying evidence still requires verification.'
      : 'The reported figure should be reconciled before it is relied upon in sustainability disclosures.',
    limitation: 'The supplied emission factor and source evidence have not been independently authenticated. This calculation is not a complete emissions inventory or a legal compliance determination.'
  }
}
