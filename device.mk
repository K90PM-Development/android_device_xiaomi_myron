#
# SPDX-FileCopyrightText: The LineageOS Project
# SPDX-License-Identifier: Apache-2.0
#

# Inherit from sm8850-common
$(call inherit-product, device/xiaomi/sm8850-common/common.mk)

# Recovery touch processing uses these libraries before vendor is mounted.
PRODUCT_PACKAGES += \
    libbinder.recovery \
    libhardware.recovery \
    libjsoncpp.recovery

PRODUCT_COPY_FILES += \
    $(LOCAL_PATH)/rootdir/etc/init.recovery.myron.rc:$(TARGET_COPY_OUT_RECOVERY)/root/init.recovery.myron.rc

# Get non-open-source specific aspects
$(call inherit-product, vendor/xiaomi/myron/myron-vendor.mk)

# Call miuicamera
$(call inherit-product, device/xiaomi/myron-miuicamera/device.mk)

PRODUCT_COPY_FILES += \
    $(LOCAL_PATH)/configs/audio/odm/resourcemanager_canoe_mtp.xml:$(TARGET_COPY_OUT_ODM)/etc/audio/sku_canoe/resourcemanager_canoe_mtp.xml \
    $(LOCAL_PATH)/configs/audio/resourcemanager_canoe_mtp.xml:$(TARGET_COPY_OUT_VENDOR)/etc/audio/sku_canoe/resourcemanager_canoe_mtp.xml \
    $(LOCAL_PATH)/configs/audio/audio_module_config_primary.xml:$(TARGET_COPY_OUT_VENDOR)/etc/audio/audio_module_config_primary.xml \
    $(LOCAL_PATH)/configs/audio/odm/dax-default.xml:$(TARGET_COPY_OUT_ODM)/etc/dolby/dax-default.xml \
    $(LOCAL_PATH)/configs/audio/odm/dax-default.xml:$(TARGET_COPY_OUT_VENDOR)/etc/dolby/dax-default.xml

# Camera
PRODUCT_PACKAGES += \
    vendor.qti.hardware.camera.offlinecamera-V2-ndk.vendor

# Euicc
PRODUCT_PACKAGES += \
    EuiccGoogle \
    EuiccPolicy \
    EuiccPolicyXiaomi \
    init.myron.rc

# Keymint
PRODUCT_SOONG_NAMESPACES += \
    hardware/nxp/keymint/generic \
    hardware/nxp/weaver/generic

PRODUCT_PACKAGES += \
    android.hardware.security.keymint3-service.strongbox.nxp \
    android.hardware.weaver-service.nxp

# Properties
PRODUCT_COPY_FILES += \
    $(LOCAL_PATH)/configs/properties/odm_CN.prop:$(TARGET_COPY_OUT_ODM)/etc/odm_CN.prop \
    $(LOCAL_PATH)/configs/properties/odm_GL.prop:$(TARGET_COPY_OUT_ODM)/etc/odm_GL.prop \
    $(LOCAL_PATH)/configs/properties/system_ext_CN.prop:$(TARGET_COPY_OUT_SYSTEM_EXT)/etc/system_ext_CN.prop \
    $(LOCAL_PATH)/configs/properties/system_ext_GL.prop:$(TARGET_COPY_OUT_SYSTEM_EXT)/etc/system_ext_GL.prop

# Sensors
PRODUCT_PACKAGES += \
    sensors.qsh_wrapper

# USB
PRODUCT_COPY_FILES += \
    $(LOCAL_PATH)/configs/usb/usb_compositions.conf:$(TARGET_COPY_OUT_ODM)/etc/usb_compositions.conf

# Soong namespaces
PRODUCT_SOONG_NAMESPACES += \
    $(LOCAL_PATH)

# Overlays
PRODUCT_PACKAGES += \
    ApertureOverlayMyron \
    FrameworksResMyron \
    MyronEuiccOverlay \
    NfcOverlayMyron \
    SettingsOverlayMyron \
    SettingsProviderOverlayMyron \
    SettingsProviderOverlayMyronCN \
    SystemUIResMyron \
    WifiOverlayMyron \
    WifiOverlayMyronCN

# Udfps
TARGET_HAS_UDFPS := true
