interface Translation {
  locale: string;
  value: string;
}

export function localizedLabel(
  labels: Record<string, unknown> | null,
  locale = "fr",
): string | undefined {
  if (!labels) {
    return undefined;
  }

  const localized = labels[locale];
  if (typeof localized === "string") {
    return localized;
  }

  return Object.values(labels).find(
    (value): value is string => typeof value === "string",
  );
}

export function localizedTranslation(
  translations: Translation[],
  locale = "fr",
): string | undefined {
  return (
    translations.find((translation) => translation.locale === locale) ??
    translations[0]
  )?.value;
}

export function localizedVariantLabels(
  variantIds: string[],
  labelsByVariant: Record<string, unknown>,
  locale = "fr",
): string[] {
  return variantIds.map((variantId) => {
    const labels = labelsByVariant[variantId];
    if (labels && typeof labels === "object" && !Array.isArray(labels)) {
      return (
        localizedLabel(labels as Record<string, unknown>, locale) ?? variantId
      );
    }
    return variantId;
  });
}
