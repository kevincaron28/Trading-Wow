/** Google Play Billing for "Remove ads" (loaded only by the Android app's bundle, see removeAds.ts). */
import { NativePurchases, PURCHASE_TYPE } from "@capgo/native-purchases";
import { REMOVE_ADS_PRODUCT, type BillingStore } from "./removeAds";

const productType = PURCHASE_TYPE.INAPP;

export const playStore: BillingStore = {
  async price() {
    const { isBillingSupported } = await NativePurchases.isBillingSupported();
    if (!isBillingSupported) return null;
    const { products } = await NativePurchases.getProducts({ productIdentifiers: [REMOVE_ADS_PRODUCT], productType });
    return products.find((p) => p.identifier === REMOVE_ADS_PRODUCT)?.priceString ?? null;
  },
  async purchases() {
    return (await NativePurchases.getPurchases({ productType })).purchases;
  },
  async buy() {
    // Not consumable: bought once, kept, and acknowledged by the plugin (Play refunds unacknowledged purchases).
    await NativePurchases.purchaseProduct({ productIdentifier: REMOVE_ADS_PRODUCT, productType, quantity: 1 });
  },
  async restore() {
    await NativePurchases.restorePurchases();
  },
};
