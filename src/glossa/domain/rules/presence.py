"""Presence and Coverage rules for the glossa docstring linter."""

from __future__ import annotations

from typing import Callable, cast

from glossa.domain.contracts import (
    ALL_TARGET_KINDS,
    CALLABLE_TARGET_KINDS,
    Confidence,
    Diagnostic,
    ExceptionEvidence,
    ExceptionFact,
    LintTarget,
    RuleOptionDescriptor,
    Severity,
    SignatureFacts,
    TargetKind,
    Visibility,
    WarningFact,
)
from glossa.domain.models import InventorySectionKind, TypedSectionKind
from glossa.domain.rules import Rule, RuleContext, RuleMetadata, make_diagnostic
from glossa.domain.rules._options import validate_bool, validate_positive_int
from glossa.domain.rules._parameters import documentable_param_names, init_params_on_class

_GROUP = "presence"
_NON_PUBLIC_HELPERS_OPTION = "include_non_public_helpers"
_INCLUDE_TEST_FUNCTIONS_OPTION = "include_test_functions"

_NON_PUBLIC_AND_TEST_OPTION_SCHEMA: tuple[RuleOptionDescriptor, ...] = (
    RuleOptionDescriptor(_INCLUDE_TEST_FUNCTIONS_OPTION, False, validate_bool),
    RuleOptionDescriptor(_NON_PUBLIC_HELPERS_OPTION, False, validate_bool),
)


def _is_dataclass_decorator(decorator: str) -> bool:
    """Return True when *decorator* denotes ``dataclass``."""
    head = decorator.split("(", 1)[0].strip()
    return head == "dataclass" or head.endswith(".dataclass")


# ---------------------------------------------------------------------------
# Parameterized rule factories
# ---------------------------------------------------------------------------


def _make_missing_docstring_rule(
    kind: TargetKind,
    name: str,
    description: str,
    message: str,
) -> type[Rule]:
    """Factory: fire if a public target of *kind* has no docstring."""

    class _Rule:
        """Rule that reports a public symbol of the given kind without a docstring."""

        metadata = RuleMetadata(
            name=name,
            group=_GROUP,
            description=description,
            default_severity=Severity.CONVENTION,
            applies_to=frozenset({kind}),
            fixable=False,
            requires_docstring=False,
        )

        def evaluate(self, target: LintTarget, context: RuleContext) -> tuple[Diagnostic, ...]:
            """Report the symbol if it is public, of the kind of the rule, and has no docstring."""
            if (
                target.kind is kind
                and target.visibility is Visibility.PUBLIC
                and target.docstring is None
            ):
                return (make_diagnostic(self, target, context, message),)
            return ()

    _Rule.__name__ = name
    _Rule.__qualname__ = name
    _Rule.__doc__ = description
    return _Rule


def _make_missing_section_rule(
    name: str,
    description: str,
    message: str,
    section_kind: TypedSectionKind,
    signature_predicate: Callable[[SignatureFacts], bool],
    applies_to: frozenset[TargetKind],
    option_key: str | None = None,
    option_schema: tuple[RuleOptionDescriptor, ...] = (),
) -> type[Rule]:
    """Factory: fire if a signature predicate is True but section is missing."""

    class _Rule:
        """Rule that reports a docstring without the section that the signature requires."""

        metadata = RuleMetadata(
            name=name,
            group=_GROUP,
            description=description,
            default_severity=Severity.WARNING,
            applies_to=applies_to,
            fixable=True,
            option_schema=option_schema,
        )

        def evaluate(self, target: LintTarget, context: RuleContext) -> tuple[Diagnostic, ...]:
            """Report the symbol if its signature requires the section and its docstring lacks it.

            The options decide whether tests, non-public symbols and properties are evaluated.
            """
            if target.docstring is None or target.signature is None:
                return ()
            if target.is_test_target and not context.policy.options.get(
                _INCLUDE_TEST_FUNCTIONS_OPTION, False
            ):
                return ()
            if target.visibility is not Visibility.PUBLIC and not context.policy.options.get(
                _NON_PUBLIC_HELPERS_OPTION, False
            ):
                return ()
            if not signature_predicate(target.signature):
                return ()

            if option_key is not None and target.kind is TargetKind.PROPERTY:
                if not context.policy.options[option_key]:
                    return ()

            if not target.docstring.has_typed_section(section_kind):
                return (make_diagnostic(self, target, context, message),)
            return ()

    _Rule.__name__ = name
    _Rule.__qualname__ = name
    _Rule.__doc__ = description
    return _Rule


def _make_missing_fact_section_rule(
    name: str,
    description: str,
    message: str,
    fact_accessor: Callable[[LintTarget], tuple[ExceptionFact, ...] | tuple[WarningFact, ...]],
    section_kind: TypedSectionKind,
    confidence_filter: Confidence = Confidence.HIGH,
    exclude_evidence: ExceptionEvidence | None = None,
    option_schema: tuple[RuleOptionDescriptor, ...] = (),
) -> type[Rule]:
    """Factory: fire if high-confidence facts exist but section is missing."""

    class _Rule:
        """Rule that reports a docstring without the section that the body requires."""

        metadata = RuleMetadata(
            name=name,
            group=_GROUP,
            description=description,
            default_severity=Severity.WARNING,
            applies_to=CALLABLE_TARGET_KINDS,
            fixable=False,
            option_schema=option_schema,
        )

        def evaluate(self, target: LintTarget, context: RuleContext) -> tuple[Diagnostic, ...]:
            """Report the symbol if its body requires the section and its docstring lacks it.

            The options decide whether tests and non-public symbols are evaluated.
            """
            if target.docstring is None:
                return ()
            if target.is_test_target and not context.policy.options.get(
                _INCLUDE_TEST_FUNCTIONS_OPTION, False
            ):
                return ()
            if target.visibility is not Visibility.PUBLIC and not context.policy.options.get(
                _NON_PUBLIC_HELPERS_OPTION, False
            ):
                return ()
            facts = fact_accessor(target)
            relevant = [
                f
                for f in facts
                if f.confidence is confidence_filter
                and not (
                    exclude_evidence is not None
                    and isinstance(f, ExceptionFact)
                    and f.evidence is exclude_evidence
                )
            ]
            if not relevant:
                return ()

            if not target.docstring.has_typed_section(section_kind):
                return (make_diagnostic(self, target, context, message),)
            return ()

    _Rule.__name__ = name
    _Rule.__qualname__ = name
    _Rule.__doc__ = description
    return _Rule


# ---------------------------------------------------------------------------
# missing-module-docstring
# ---------------------------------------------------------------------------

MissingModuleDocstring = _make_missing_docstring_rule(
    kind=TargetKind.MODULE,
    name="missing-module-docstring",
    description="Missing public module docstring.",
    message="Missing docstring in public module.",
)


# ---------------------------------------------------------------------------
# missing-class-docstring
# ---------------------------------------------------------------------------

MissingClassDocstring = _make_missing_docstring_rule(
    kind=TargetKind.CLASS,
    name="missing-class-docstring",
    description="Missing public class docstring.",
    message="Missing docstring in public class.",
)


# ---------------------------------------------------------------------------
# missing-callable-docstring
# ---------------------------------------------------------------------------


class MissingCallableDocstring:
    """Missing public callable docstring."""

    metadata = RuleMetadata(
        name="missing-callable-docstring",
        group=_GROUP,
        description="Missing public callable docstring.",
        default_severity=Severity.CONVENTION,
        applies_to=frozenset({TargetKind.FUNCTION, TargetKind.METHOD, TargetKind.PROPERTY}),
        fixable=False,
        requires_docstring=False,
        option_schema=(
            RuleOptionDescriptor("include_test_functions", False, validate_bool),
            RuleOptionDescriptor("include_private_helpers", False, validate_bool),
        ),
    )

    def evaluate(
        self,
        target: LintTarget,
        context: RuleContext,
    ) -> tuple[Diagnostic, ...]:
        """Report a callable without a docstring.

        A test is reported only with the option ``include_test_functions``, and a callable that is
        not public only with the option ``include_private_helpers``.
        """
        if target.docstring is not None:
            return ()

        include_test = context.policy.options["include_test_functions"]
        if not include_test and target.is_test_target:
            return ()

        is_public = target.visibility is Visibility.PUBLIC
        if not is_public and not context.policy.options["include_private_helpers"]:
            return ()

        scope = "public" if is_public else "private"
        return (make_diagnostic(self, target, context, f"Missing docstring in {scope} callable."),)


# ---------------------------------------------------------------------------
# missing-parameters-section
# ---------------------------------------------------------------------------


class MissingParametersSection:
    """Missing Parameters section for documentable parameters."""

    metadata = RuleMetadata(
        name="missing-parameters-section",
        group=_GROUP,
        description="Missing Parameters section for documentable parameters.",
        default_severity=Severity.WARNING,
        applies_to=frozenset({TargetKind.FUNCTION, TargetKind.METHOD, TargetKind.CLASS}),
        fixable=True,
        option_schema=_NON_PUBLIC_AND_TEST_OPTION_SCHEMA,
    )

    def evaluate(
        self,
        target: LintTarget,
        context: RuleContext,
    ) -> tuple[Diagnostic, ...]:
        """Report a callable or a class whose parameters have no Parameters section.

        A constructor is not reported when the docstring of its class holds the section. The options
        decide whether tests and non-public symbols are evaluated.
        """
        if target.is_test_target and not context.policy.options.get(
            _INCLUDE_TEST_FUNCTIONS_OPTION, False
        ):
            return ()
        if target.visibility is not Visibility.PUBLIC and not context.policy.options.get(
            _NON_PUBLIC_HELPERS_OPTION, False
        ):
            return ()

        if not documentable_param_names(target):
            return ()

        if init_params_on_class(target):
            return ()

        if target.docstring is None or not target.docstring.has_typed_section(
            TypedSectionKind.PARAMETERS
        ):
            return (
                make_diagnostic(
                    self,
                    target,
                    context,
                    "Missing Parameters section for documentable parameters.",
                ),
            )
        return ()


# ---------------------------------------------------------------------------
# missing-returns-section
# ---------------------------------------------------------------------------

MissingReturnsSection = _make_missing_section_rule(
    name="missing-returns-section",
    description="Missing Returns section where required.",
    message="Missing Returns section where required.",
    section_kind=TypedSectionKind.RETURNS,
    signature_predicate=lambda s: s.returns_value,
    applies_to=CALLABLE_TARGET_KINDS,
    option_key="simple_property_requires_returns",
    option_schema=(
        RuleOptionDescriptor("simple_property_requires_returns", True, validate_bool),
        *_NON_PUBLIC_AND_TEST_OPTION_SCHEMA,
    ),
)


# ---------------------------------------------------------------------------
# missing-yields-section
# ---------------------------------------------------------------------------

MissingYieldsSection = _make_missing_section_rule(
    name="missing-yields-section",
    description="Missing Yields section for generators.",
    message="Missing Yields section for generator.",
    section_kind=TypedSectionKind.YIELDS,
    signature_predicate=lambda s: s.yields_value,
    applies_to=CALLABLE_TARGET_KINDS,
    option_schema=_NON_PUBLIC_AND_TEST_OPTION_SCHEMA,
)


# ---------------------------------------------------------------------------
# missing-raises-section
# ---------------------------------------------------------------------------

MissingRaisesSection = _make_missing_fact_section_rule(
    name="missing-raises-section",
    description="Missing Raises section for public-contract exceptions.",
    message="Missing Raises section for public-contract exceptions.",
    fact_accessor=lambda t: t.exceptions,
    section_kind=TypedSectionKind.RAISES,
    confidence_filter=Confidence.HIGH,
    exclude_evidence=ExceptionEvidence.RERAISE,
    option_schema=_NON_PUBLIC_AND_TEST_OPTION_SCHEMA,
)


# ---------------------------------------------------------------------------
# missing-warns-section
# ---------------------------------------------------------------------------

MissingWarnsSection = _make_missing_fact_section_rule(
    name="missing-warns-section",
    description="Missing Warns section for public warnings.",
    message="Missing Warns section for public warnings.",
    fact_accessor=lambda t: t.warnings,
    section_kind=TypedSectionKind.WARNS,
    confidence_filter=Confidence.HIGH,
    option_schema=_NON_PUBLIC_AND_TEST_OPTION_SCHEMA,
)


# ---------------------------------------------------------------------------
# missing-module-inventory
# ---------------------------------------------------------------------------


class MissingModuleInventory:
    """Missing module Classes/Functions inventory when required."""

    metadata = RuleMetadata(
        name="missing-module-inventory",
        group=_GROUP,
        description="Missing module Classes/Functions inventory when required.",
        default_severity=Severity.CONVENTION,
        applies_to=frozenset({TargetKind.MODULE}),
        fixable=True,
        option_schema=(RuleOptionDescriptor("inventory_threshold", 3, validate_positive_int),),
    )

    def evaluate(
        self,
        target: LintTarget,
        context: RuleContext,
    ) -> tuple[Diagnostic, ...]:
        """Report a module with many public symbols whose docstring does not list them.

        The classes and the functions are counted separately, and each group requires its section
        from ``inventory_threshold`` symbols on.
        """
        threshold = cast(int, context.policy.options["inventory_threshold"])

        public_classes = sum(
            1 for sym in target.module_symbols if sym.kind == "class" and sym.is_public
        )
        public_functions = sum(
            1 for sym in target.module_symbols if sym.kind == "function" and sym.is_public
        )

        if target.docstring is None:
            return ()

        diagnostics: list[Diagnostic] = []

        if public_classes >= threshold and not target.docstring.has_inventory_section(
            InventorySectionKind.CLASSES
        ):
            diagnostics.append(
                make_diagnostic(
                    self,
                    target,
                    context,
                    "Missing Classes inventory section in module docstring.",
                )
            )

        if public_functions >= threshold and not target.docstring.has_inventory_section(
            InventorySectionKind.FUNCTIONS
        ):
            diagnostics.append(
                make_diagnostic(
                    self,
                    target,
                    context,
                    "Missing Functions inventory section in module docstring.",
                )
            )

        return tuple(diagnostics)


# ---------------------------------------------------------------------------
# missing-attributes-section
# ---------------------------------------------------------------------------


class MissingAttributesSection:
    """Missing Attributes section where class attributes require documentation."""

    metadata = RuleMetadata(
        name="missing-attributes-section",
        group=_GROUP,
        description="Missing Attributes section where class attributes require documentation.",
        default_severity=Severity.WARNING,
        applies_to=frozenset({TargetKind.CLASS}),
        fixable=False,
        option_schema=(
            RuleOptionDescriptor(_INCLUDE_TEST_FUNCTIONS_OPTION, False, validate_bool),
            RuleOptionDescriptor(_NON_PUBLIC_HELPERS_OPTION, False, validate_bool),
            RuleOptionDescriptor("dataclass_requires_attributes", False, validate_bool),
        ),
    )

    def evaluate(
        self,
        target: LintTarget,
        context: RuleContext,
    ) -> tuple[Diagnostic, ...]:
        """Report a class with public attributes whose docstring has no Attributes section.

        The options decide whether tests, non-public classes and data classes are evaluated.
        """
        if target.is_test_target and not context.policy.options[_INCLUDE_TEST_FUNCTIONS_OPTION]:
            return ()
        if (
            target.visibility is not Visibility.PUBLIC
            and not context.policy.options[_NON_PUBLIC_HELPERS_OPTION]
        ):
            return ()
        if not context.policy.options["dataclass_requires_attributes"] and any(
            _is_dataclass_decorator(dec) for dec in target.decorators
        ):
            return ()

        public_attrs = [a for a in target.attributes if a.is_public]
        if not public_attrs:
            return ()

        if target.docstring is None or not target.docstring.has_typed_section(
            TypedSectionKind.ATTRIBUTES
        ):
            return (
                make_diagnostic(
                    self,
                    target,
                    context,
                    "Missing Attributes section for public class attributes.",
                ),
            )
        return ()


# ---------------------------------------------------------------------------
# params-in-init-not-class
# ---------------------------------------------------------------------------


class ParamsInInitNotClass:
    """Constructor parameters documented in __init__ instead of class docstring."""

    metadata = RuleMetadata(
        name="params-in-init-not-class",
        group=_GROUP,
        description="Constructor parameters documented in __init__ instead of class docstring.",
        default_severity=Severity.WARNING,
        applies_to=frozenset({TargetKind.CLASS}),
        fixable=False,
    )

    def evaluate(
        self,
        target: LintTarget,
        context: RuleContext,
    ) -> tuple[Diagnostic, ...]:
        """Report a class whose parameters are documented by its constructor only."""
        constructor = target.related.constructor
        if constructor is None:
            return ()

        constructor_has_params_section = (
            constructor.docstring is not None
            and constructor.docstring.has_typed_section(TypedSectionKind.PARAMETERS)
        )
        class_has_params_section = (
            target.docstring is not None
            and target.docstring.has_typed_section(TypedSectionKind.PARAMETERS)
        )

        if constructor_has_params_section and not class_has_params_section:
            return (
                make_diagnostic(
                    self,
                    target,
                    context,
                    "Constructor parameters are documented in __init__ "
                    "instead of the class docstring.",
                ),
            )
        return ()


# ---------------------------------------------------------------------------
# missing-deprecation-directive
# ---------------------------------------------------------------------------


class MissingDeprecationDirective:
    """Missing deprecation directive for deprecated public API."""

    metadata = RuleMetadata(
        name="missing-deprecation-directive",
        group=_GROUP,
        description="Missing deprecation directive for deprecated public API.",
        default_severity=Severity.WARNING,
        applies_to=ALL_TARGET_KINDS,
        fixable=False,
    )

    def evaluate(
        self,
        target: LintTarget,
        context: RuleContext,
    ) -> tuple[Diagnostic, ...]:
        """Report a symbol that a decorator marks as deprecated, unlike its docstring."""
        has_deprecated_decorator = any("deprecated" in dec.lower() for dec in target.decorators)
        if not has_deprecated_decorator:
            return ()

        if target.docstring is None or target.docstring.deprecation is None:
            return (
                make_diagnostic(
                    self,
                    target,
                    context,
                    "Deprecated public API is missing a deprecation directive in its docstring.",
                ),
            )
        return ()
