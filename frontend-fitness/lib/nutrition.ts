/** Dépense énergétique journalière (Mifflin-St Jeor × niveau d'activité), affichée sur la page Nutrition. */
export function calculateTDEE(weight: number, height: number, age: number, male: boolean, activityLevel: number): number {
  const bmr = male ? 10 * weight + 6.25 * height - 5 * age + 5 : 10 * weight + 6.25 * height - 5 * age - 161;
  return Math.round(bmr * activityLevel);
}
