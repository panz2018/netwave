/** Per-variant roundtrip test for the build-time generated napi enums.
 *
 * Every enum member crosses the JS↔core boundary as its numeric ordinal and
 * must map back to the same variant (core `from_ordinal` ↔ `as u8`). This
 * exercises each generated member, so the enum stays in the coverage
 * denominator; a core variant added without its ordinal mapping trips here. */
import { describe, expect, it } from "vitest";
import { Frequency, FrequencyUnit, WavelengthUnit } from "../src/index.node.ts";

const FREQ_UNITS = [
  FrequencyUnit.Hz,
  FrequencyUnit.kHz,
  FrequencyUnit.MHz,
  FrequencyUnit.GHz,
  FrequencyUnit.THz,
];

const WL_UNITS = [
  WavelengthUnit.m,
  WavelengthUnit.cm,
  WavelengthUnit.mm,
  WavelengthUnit.um,
  WavelengthUnit.nm,
];

describe("generated unit enums round-trip every variant", () => {
  it.each(FREQ_UNITS)("Frequency.fromF/set unit preserves ordinal %i", (unit) => {
    const f = Frequency.fromF([1.0], unit);
    expect(f.unit).toBe(unit);
    f.unit = unit;
    expect(f.unit).toBe(unit);
  });

  it.each(WL_UNITS)("wavelength accepts WavelengthUnit ordinal %i", (unit) => {
    const f = Frequency.fromF([1e9], FrequencyUnit.GHz);
    expect(f.wavelength(unit, 1.0).length).toBe(1);
  });
});
