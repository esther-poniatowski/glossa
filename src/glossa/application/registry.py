"""Rule registry and plugin loading orchestration."""

from __future__ import annotations

from dataclasses import dataclass

from glossa.domain.rules import Rule
from glossa.domain.rules.anti_patterns import (
    EmptyDocstring,
    RedundantReturnsNone,
    RstNoteWarningDirective,
    TrivialDunderDocstring,
)
from glossa.domain.rules.presence import (
    MissingAttributesSection,
    MissingCallableDocstring,
    MissingClassDocstring,
    MissingDeprecationDirective,
    MissingModuleDocstring,
    MissingModuleInventory,
    MissingParametersSection,
    MissingRaisesSection,
    MissingReturnsSection,
    MissingWarnsSection,
    MissingYieldsSection,
    ParamsInInitNotClass,
)
from glossa.domain.rules.prose import (
    FirstPersonVoice,
    MarkdownInDocstring,
    MissingBlankAfterSummary,
    MissingPeriod,
    NonImperativeSummary,
    SecondPersonVoice,
)
from glossa.domain.rules.structure import (
    ExamplesInNonEntryModule,
    ExtraneousParameter,
    MalformedDeprecation,
    MalformedUnderline,
    RstDirectiveInsteadOfSection,
    SectionOrder,
    UndocumentedParameter,
)
from glossa.domain.rules.typed_entries import (
    MissingAttributeType,
    MissingParamType,
    MissingReturnType,
    ParamTypeMismatch,
    ReturnTypeMismatch,
    YieldTypeMismatch,
)


@dataclass(frozen=True)
class RuleRegistry:
    """Rules available to a run, built-in rules and rules of the plugins."""

    builtins: tuple[Rule, ...]
    plugins: tuple[Rule, ...]

    def all_rules(self) -> tuple[Rule, ...]:
        return self.builtins + self.plugins


def build_builtin_registry() -> RuleRegistry:
    """Instantiate all built-in rule classes and return a populated RuleRegistry.

    Instantiates each rule class of the sub-modules of ``glossa.domain.rules``,
    and bundles them into a :class:`RuleRegistry` with an empty plugins tuple.

    Returns
    -------
    RuleRegistry
        A registry containing all built-in rules and no plugin rules.
    """
    builtins: tuple[Rule, ...] = (
        MissingModuleDocstring(),
        MissingClassDocstring(),
        MissingCallableDocstring(),
        MissingParametersSection(),
        MissingReturnsSection(),
        MissingYieldsSection(),
        MissingRaisesSection(),
        MissingWarnsSection(),
        MissingModuleInventory(),
        MissingAttributesSection(),
        ParamsInInitNotClass(),
        MissingDeprecationDirective(),
        NonImperativeSummary(),
        MissingPeriod(),
        MissingBlankAfterSummary(),
        FirstPersonVoice(),
        SecondPersonVoice(),
        MarkdownInDocstring(),
        MalformedUnderline(),
        SectionOrder(),
        UndocumentedParameter(),
        ExtraneousParameter(),
        MalformedDeprecation(),
        RstDirectiveInsteadOfSection(),
        ExamplesInNonEntryModule(),
        MissingParamType(),
        ParamTypeMismatch(),
        MissingReturnType(),
        ReturnTypeMismatch(),
        YieldTypeMismatch(),
        MissingAttributeType(),
        EmptyDocstring(),
        TrivialDunderDocstring(),
        RedundantReturnsNone(),
        RstNoteWarningDirective(),
    )

    return RuleRegistry(builtins=builtins, plugins=())
