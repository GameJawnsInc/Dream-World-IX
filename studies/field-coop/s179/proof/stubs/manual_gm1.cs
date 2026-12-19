// GM1 probe ONLY: the EMPTY-FEATURE bench. The real SupportingAbilityFeature (Memoria/Data/Characters/CharacterAbilityGems.cs:43) evaluates
// AbilityFeatures.txt formulas through NCalc (TriggerOnEnable :215, TriggerSpecialSA :99); a feature with no effects is a no-op loop there,
// which is what these are. Forced / banished / hidden sets and stat boosts are therefore NOT exercised offline.
using System;
namespace Memoria.Data
{
    public class SupportingAbilityFeature
    {
        public void TriggerSpecialSA(PLAYER play) { }
        public void TriggerOnEnable(PLAYER play) { }
    }
}
