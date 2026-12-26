#
# SPDX-FileCopyrightText: The LineageOS Project
# SPDX-License-Identifier: Apache-2.0
#

# Inherit from products. Most specific first.
$(call inherit-product, $(SRC_TARGET_DIR)/product/core_64_bit_only.mk)
$(call inherit-product, $(SRC_TARGET_DIR)/product/full_base_telephony.mk)

# Inherit some common Lineage stuff.
EVO_BUILD_TYPE := Unofficial
TARGET_HAS_UDFPS := true
TARGET_PROVIDES_FACE_UNLOCK_HAL := true
TARGET_PROVIDES_WFD := true
$(call inherit-product, vendor/lineage/config/common_full_phone.mk)

# Inherit from myron device.
$(call inherit-product, device/xiaomi/myron/device.mk)

## Device identifier
PRODUCT_DEVICE := myron
PRODUCT_NAME := lineage_myron
PRODUCT_BRAND := Redmi
PRODUCT_MODEL := 25102RKBEC
PRODUCT_MANUFACTURER := Xiaomi

PRODUCT_BRAND_FOR_ATTESTATION := Redmi
PRODUCT_DEVICE_FOR_ATTESTATION := myron
PRODUCT_MANUFACTURER_FOR_ATTESTATION := Xiaomi
PRODUCT_MODEL_FOR_ATTESTATION := 25102RKBEC
PRODUCT_NAME_FOR_ATTESTATION := myron

TARGET_BOOT_ANIMATION_RES := 1080
TARGET_BUILD_APERTURE_CAMERA := true
TARGET_INCLUDE_ACCORD := false

BUILD_FINGERPRINT := Redmi/myron/myron:17/CP2A.260605.016/OS4.0.6.0.XPMCNXM:user/release-keys
BUILD_SYSTEM_FINGERPRINT := Redmi/myron/myron:17/CP2A.260605.016/OS4.0.6.0.XPMCNXM:user/release-keys

PRODUCT_BUILD_PROP_OVERRIDES += \
    BuildDesc="myron-user 17 CP2A.260605.016 OS4.0.6.0.XPMCNXM release-keys" \
    BuildFingerprint=Redmi/myron/myron:17/CP2A.260605.016/OS4.0.6.0.XPMCNXM:user/release-keys \
    BuildSystemFingerprint=Redmi/myron/myron:17/CP2A.260605.016/OS4.0.6.0.XPMCNXM:user/release-keys \
    BuildNumber=OS4.0.6.0.XPMCNXM \
    BuildId=CP2A.260605.016
