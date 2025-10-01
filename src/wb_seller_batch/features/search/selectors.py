from __future__ import annotations

PRODUCT_CARD_SEL = "article[data-nm-id]"
SELLER_INFO_BLOCK_SEL = "section.seller-info, .product-page__seller-wrap, .catalog-page__seller-details"
PRODUCT_SELLER_LINK_SEL = ",".join([
    "a.seller-info__link[href*='wildberries.ru/seller/']",
    "a.seller-info__link[href^='/seller/']",
    "a.seller-and-brand__link[href*='wildberries.ru/seller/']",
    "a[data-name-for-wba='Item_Seller_Info_GoToShop']",
    "a[href^='https://www.wildberries.ru/seller/']",
    "a[href^='/seller/']",
])
TIP_TRIGGER_SEL = "span.seller-details__tip-info, .seller-details__tip-info"
TOOLTIP_PREFERRED_SEL = "div.tooltip__content, .tooltip__content"
TOOLTIP_FALLBACK_SEL = (
    "div[role='tooltip'], .tippy-content, .tippy-box, .popup-informer, .seller-details__tip, .seller-details__tooltip"
)
ALL_TOOLTIP_SELECTORS = f"{TOOLTIP_PREFERRED_SEL}, {TOOLTIP_FALLBACK_SEL}"
