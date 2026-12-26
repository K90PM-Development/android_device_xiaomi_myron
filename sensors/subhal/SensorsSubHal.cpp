/*
 * SPDX-FileCopyrightText: The LineageOS Project
 * SPDX-License-Identifier: Apache-2.0
 */

#include "SensorsSubHal.h"

#include <android-base/logging.h>
#include <android-base/stringprintf.h>
#include <dlfcn.h>
#include <time.h>
#include <unistd.h>

#include <algorithm>
#include <cmath>
#include <cstdint>

using ::android::base::StringPrintf;
using ::android::hardware::sensors::V1_0::SensorFlagBits;
using ::android::hardware::sensors::V2_0::implementation::ScopedWakelock;
using ::android::hardware::sensors::V2_1::SensorInfo;
using ::android::hardware::sensors::V2_1::SensorType;
using ::android::hardware::sensors::V2_1::implementation::ISensorsSubHal;

namespace android {
namespace hardware {
namespace sensors {
namespace V2_1 {
namespace subhal {
namespace implementation {
namespace qsh_wrapper {

namespace {
constexpr auto kLibName = "sensors.qsh.so";
constexpr auto kRearLightType = "xiaomi.sensor.back_lux";
constexpr auto kTorchProp = "system_ext.sensors.torch";
constexpr int64_t kTorchHoldoffNs = 1800LL * 1000000;

int64_t NowNs() {
    timespec ts;
    clock_gettime(CLOCK_BOOTTIME, &ts);
    return ts.tv_sec * 1000000000LL + ts.tv_nsec;
}
};  // anonymous namespace

SensorsSubHal::SensorsSubHal()
    : lib_handle_(dlopen(kLibName, RTLD_NOW), [](void* p) {
          if (p) dlclose(p);
      }),
      proxy_(new CallbackProxy(*this)) {
    if (!lib_handle_) {
        LOG(FATAL) << __func__ << ": dlopen " << kLibName << " failed: " << dlerror();
    }

    auto get_sub_hal = reinterpret_cast<ISensorsSubHal* (*)(uint32_t*)>(
            dlsym(lib_handle_.get(), "sensorsHalGetSubHal_2_1"));
    if (!get_sub_hal) {
        LOG(FATAL) << __func__ << ": dlsym sensorsHalGetSubHal_2_1 failed: " << dlerror();
    }

    uint32_t version = 0;
    impl_ = get_sub_hal(&version);
    if (!impl_ || version != SUB_HAL_2_1_VERSION) {
        LOG(FATAL) << __func__ << ": invalid sub-HAL impl=" << impl_ << " version=" << version;
    }
}

SensorsSubHal::~SensorsSubHal() {
    impl_ = nullptr;
    lib_handle_.reset();
}

Return<Result> SensorsSubHal::setOperationMode(OperationMode mode) {
    return impl_->setOperationMode(mode);
}

Return<Result> SensorsSubHal::activate(int32_t sensor_handle, bool enabled) {
    std::lock_guard<std::mutex> control_lock(control_mutex_);
    if (IsRearLight(sensor_handle)) {
        FrameworkRear prev_fw_rear;
        {
            std::lock_guard<std::mutex> lock(mutex_);
            prev_fw_rear = fw_rear_;
            fw_rear_.active = enabled;
        }
        Result ret = UpdateRearLight();
        if (ret != Result::OK) {
            std::lock_guard<std::mutex> lock(mutex_);
            fw_rear_ = prev_fw_rear;
        }
        return ret;
    }

    Result ret = impl_->activate(sensor_handle, enabled);
    bool front = false;
    {
        std::lock_guard<std::mutex> lock(mutex_);
        auto it = front_lights_.find(sensor_handle);
        if (it == front_lights_.end() || ret != Result::OK) return ret;
        it->second.active = enabled;
        it->second.has_lux = false;
        front = true;
    }
    if (front) {
        Result rear_ret = UpdateRearLight();
        if (rear_ret != Result::OK) {
            LOG(WARNING) << __func__ << ": UpdateRearLight failed: " << static_cast<int>(rear_ret);
        }
    }
    return ret;
}

Return<Result> SensorsSubHal::batch(int32_t sensor_handle, int64_t sampling_period_ns,
                                    int64_t max_report_latency_ns) {
    std::lock_guard<std::mutex> control_lock(control_mutex_);
    if (IsRearLight(sensor_handle)) {
        if (sampling_period_ns <= 0 || max_report_latency_ns < 0) {
            return Result::BAD_VALUE;
        }
        FrameworkRear prev_fw_rear;
        bool prev_rear_batched;
        {
            std::lock_guard<std::mutex> lock(mutex_);
            prev_fw_rear = fw_rear_;
            prev_rear_batched = rear_batched_;
            fw_rear_.sampling_period_ns = sampling_period_ns;
            fw_rear_.max_report_latency_ns = max_report_latency_ns;
            if (fw_rear_.active) rear_batched_ = false;
        }
        Result ret = UpdateRearLight();
        if (ret != Result::OK) {
            std::lock_guard<std::mutex> lock(mutex_);
            fw_rear_ = prev_fw_rear;
            rear_batched_ = prev_rear_batched;
        }
        return ret;
    }

    Result ret = impl_->batch(sensor_handle, sampling_period_ns, max_report_latency_ns);
    bool front = false;
    {
        std::lock_guard<std::mutex> lock(mutex_);
        auto it = front_lights_.find(sensor_handle);
        if (it != front_lights_.end() && ret == Result::OK) {
            it->second.sampling_period_ns = sampling_period_ns;
            if (it->second.active) {
                rear_batched_ = false;
                front = true;
            }
        }
    }
    if (front) {
        Result rear_ret = UpdateRearLight();
        if (rear_ret != Result::OK) {
            LOG(WARNING) << __func__ << ": UpdateRearLight failed: " << static_cast<int>(rear_ret);
        }
    }
    return ret;
}

Return<Result> SensorsSubHal::flush(int32_t sensor_handle) {
    std::lock_guard<std::mutex> control_lock(control_mutex_);
    if (IsRearLight(sensor_handle)) {
        std::lock_guard<std::mutex> lock(mutex_);
        if (!fw_rear_.active) {
            return Result::INVALID_OPERATION;
        }
    }
    return impl_->flush(sensor_handle);
}

Return<void> SensorsSubHal::registerDirectChannel(const SharedMemInfo& mem,
                                                  ISensors::registerDirectChannel_cb _hidl_cb) {
    return impl_->registerDirectChannel(mem, _hidl_cb);
}

Return<Result> SensorsSubHal::unregisterDirectChannel(int32_t channel_handle) {
    return impl_->unregisterDirectChannel(channel_handle);
}

Return<void> SensorsSubHal::configDirectReport(int32_t sensor_handle, int32_t channel_handle,
                                               RateLevel rate,
                                               ISensors::configDirectReport_cb _hidl_cb) {
    return impl_->configDirectReport(sensor_handle, channel_handle, rate, _hidl_cb);
}

Return<void> SensorsSubHal::getSensorsList_2_1(ISensors::getSensorsList_2_1_cb _hidl_cb) {
    std::vector<SensorInfo> sensors;
    impl_->getSensorsList_2_1([&](const auto& list) { sensors = list; });

    std::lock_guard<std::mutex> lock(mutex_);
    int32_t prev_rear_handle = rear_handle_;
    rear_handle_ = -1;
    float rear_max_range = 0;
    for (const auto& sensor : sensors) {
        if (sensor.typeAsString == kRearLightType && !(sensor.flags & SensorFlagBits::WAKE_UP)) {
            rear_handle_ = sensor.sensorHandle;
            rear_max_range = sensor.maxRange;
            break;
        }
    }
    if (rear_handle_ != prev_rear_handle) {
        rear_on_ = false;
        rear_batched_ = false;
        rear_sampling_period_ns_ = 0;
        rear_max_report_latency_ns_ = 0;
        rear_valid_ = false;
    }
    if (rear_handle_ < 0) {
        front_lights_.clear();
        LOG(WARNING) << "no " << kRearLightType << ", passing through";
    } else {
        std::map<int32_t, FrontLight> updated_front_lights;
        for (auto& sensor : sensors) {
            if (sensor.type != SensorType::LIGHT) continue;
            if (updated_front_lights.find(sensor.sensorHandle) == updated_front_lights.end()) {
                auto& entry = updated_front_lights[sensor.sensorHandle];
                if (auto it = front_lights_.find(sensor.sensorHandle); it != front_lights_.end()) {
                    entry = it->second;
                }
                entry.wake_up = sensor.flags & SensorFlagBits::WAKE_UP;
                LOG(INFO) << "fusing " << sensor.name << " with rear light sensor";
            }
            sensor.maxRange = std::max(sensor.maxRange, rear_max_range);
        }
        front_lights_ = std::move(updated_front_lights);
    }

    _hidl_cb(sensors);
    return Void();
}

Return<Result> SensorsSubHal::injectSensorData_2_1(const Event& event) {
    return impl_->injectSensorData_2_1(event);
}

Return<void> SensorsSubHal::debug(const hidl_handle& fd, const hidl_vec<hidl_string>& args) {
    impl_->debug(fd, args);
    if (fd.getNativeHandle() == nullptr || fd->numFds < 1) return Void();

    std::lock_guard<std::mutex> lock(mutex_);
    std::string out = StringPrintf("qsh_wrapper: rear 0x%x %s (fw: %d) lux=%.1f%s torch=%d\n",
                                   rear_handle_, rear_on_ ? "on" : "off", fw_rear_.active,
                                   rear_lux_, rear_valid_ ? "" : " (invalid)",
                                   IsTorchSuppressed());
    for (const auto& [handle, front] : front_lights_) {
        out += StringPrintf("  front 0x%x active=%d lux=%.1f sent=%.1f\n", handle, front.active,
                            front.lux, front.sent_lux);
    }
    if (write(fd->data[0], out.c_str(), out.size()) < 0) {
        PLOG(WARNING) << __func__ << ": write failed";
    }
    return Void();
}

const std::string SensorsSubHal::getName() {
    return impl_->getName();
}

Return<Result> SensorsSubHal::initialize(const sp<IHalProxyCallback>& hal_proxy_callback) {
    if (hal_proxy_callback == nullptr) return Result::BAD_VALUE;
    std::lock_guard<std::mutex> control_lock(control_mutex_);
    {
        std::lock_guard<std::mutex> lock(mutex_);
        hal_proxy_callback_ = hal_proxy_callback;
        for (auto& [handle, front] : front_lights_) {
            front.active = false;
            front.has_lux = false;
            front.timestamp = 0;
        }
        fw_rear_.active = false;
        rear_on_ = false;
        rear_batched_ = false;
        rear_sampling_period_ns_ = 0;
        rear_max_report_latency_ns_ = 0;
        rear_valid_ = false;
    }
    return impl_->initialize(proxy_);
}

sp<IHalProxyCallback> SensorsSubHal::GetCallback() {
    std::lock_guard<std::mutex> lock(mutex_);
    return hal_proxy_callback_;
}

Return<void> SensorsSubHal::onDynamicSensorsConnected(
        const hidl_vec<V1_0::SensorInfo>& sensor_infos) {
    auto cb = GetCallback();
    return cb ? cb->onDynamicSensorsConnected(sensor_infos) : Void();
}

Return<void> SensorsSubHal::onDynamicSensorsDisconnected(const hidl_vec<int32_t>& sensor_handles) {
    auto cb = GetCallback();
    return cb ? cb->onDynamicSensorsDisconnected(sensor_handles) : Void();
}

Return<void> SensorsSubHal::onDynamicSensorsConnected_2_1(
        const hidl_vec<V2_1::SensorInfo>& sensor_infos) {
    auto cb = GetCallback();
    return cb ? cb->onDynamicSensorsConnected_2_1(sensor_infos) : Void();
}

void SensorsSubHal::postEvents(const std::vector<Event>& events, ScopedWakelock wakelock) {
    std::vector<Event> out, synth_wake_up;
    sp<IHalProxyCallback> cb;
    out.reserve(events.size());
    {
        std::lock_guard<std::mutex> lock(mutex_);
        cb = hal_proxy_callback_;
        for (const auto& event : events) {
            if (rear_handle_ < 0) {
                out.push_back(event);
            } else if (event.sensorHandle == rear_handle_) {
                if (fw_rear_.active) out.push_back(event);
                if (event.sensorType == SensorType::META_DATA || !rear_on_) continue;
                if (!std::isfinite(event.u.scalar)) continue;
                rear_lux_ = event.u.scalar;
                rear_valid_ = true;
                // The front sensor is on-change, push the new fused value ourselves
                for (auto& [handle, front] : front_lights_) {
                    if (!front.active || !front.has_lux) continue;
                    float lux = FuseLux(front.lux);
                    if (lux == front.sent_lux) continue;
                    front.sent_lux = lux;
                    Event fused = event;
                    fused.sensorHandle = handle;
                    fused.sensorType = SensorType::LIGHT;
                    fused.timestamp = std::max(event.timestamp, front.timestamp + 1);
                    std::fill_n(fused.u.data.data(), fused.u.data.size(), 0.f);
                    fused.u.scalar = lux;
                    front.timestamp = fused.timestamp;
                    (front.wake_up ? synth_wake_up : out).push_back(fused);
                }
            } else if (auto it = front_lights_.find(event.sensorHandle);
                       it != front_lights_.end() && event.sensorType == SensorType::LIGHT) {
                if (!std::isfinite(event.u.scalar)) {
                    out.push_back(event);
                    continue;
                }
                Event out_event = event;
                auto& front = it->second;
                front.lux = out_event.u.scalar;
                front.has_lux = true;
                if (front.timestamp > 0) {
                    out_event.timestamp = std::max(out_event.timestamp, front.timestamp + 1);
                }
                front.timestamp = out_event.timestamp;
                front.sent_lux = FuseLux(front.lux);
                out_event.u.scalar = front.sent_lux;
                out.push_back(out_event);
            } else {
                out.push_back(event);
            }
        }
    }

    if (!cb) return;
    if (!out.empty()) cb->postEvents(out, std::move(wakelock));
    if (!synth_wake_up.empty()) {
        cb->postEvents(synth_wake_up, cb->createScopedWakelock(true));
    }
}

ScopedWakelock SensorsSubHal::createScopedWakelock(bool lock) {
    auto cb = GetCallback();
    CHECK(cb != nullptr) << "createScopedWakelock called before initialize";
    return cb->createScopedWakelock(lock);
}

bool SensorsSubHal::IsRearLight(int32_t sensor_handle) {
    std::lock_guard<std::mutex> lock(mutex_);
    return rear_handle_ >= 0 && sensor_handle == rear_handle_;
}

Result SensorsSubHal::UpdateRearLight() {
    int32_t rear;
    bool need, do_batch;
    int64_t sampling_period_ns = INT64_MAX, max_report_latency_ns;
    {
        std::lock_guard<std::mutex> lock(mutex_);
        if (rear_handle_ < 0) return Result::OK;
        rear = rear_handle_;

        bool front_active = false;
        for (const auto& [handle, front] : front_lights_) {
            if (!front.active) continue;
            front_active = true;
            sampling_period_ns = std::min(sampling_period_ns, front.sampling_period_ns);
        }
        need = front_active || fw_rear_.active;
        if (fw_rear_.active) {
            sampling_period_ns = std::min(sampling_period_ns, fw_rear_.sampling_period_ns);
        }
        max_report_latency_ns = front_active ? 0 : fw_rear_.max_report_latency_ns;
        do_batch = need && (!rear_batched_ || sampling_period_ns != rear_sampling_period_ns_ ||
                            max_report_latency_ns != rear_max_report_latency_ns_);
        if (need == rear_on_ && !do_batch) return Result::OK;
    }

    Result ret = Result::OK;
    if (do_batch) ret = impl_->batch(rear, sampling_period_ns, max_report_latency_ns);
    bool do_activate;
    {
        std::lock_guard<std::mutex> lock(mutex_);
        if (do_batch) {
            if (ret == Result::OK) {
                rear_sampling_period_ns_ = sampling_period_ns;
                rear_max_report_latency_ns_ = max_report_latency_ns;
                rear_batched_ = true;
            } else {
                rear_batched_ = false;
            }
        }
        do_activate = ret == Result::OK && need != rear_on_;
    }
    if (do_activate) ret = impl_->activate(rear, need);

    std::lock_guard<std::mutex> lock(mutex_);
    if (do_activate && ret == Result::OK) rear_on_ = need;
    if (!rear_on_) rear_valid_ = false;
    return ret;
}

float SensorsSubHal::FuseLux(float front_lux) {
    if (!rear_valid_ || IsTorchSuppressed()) return front_lux;
    return std::max(front_lux, rear_lux_);
}

bool SensorsSubHal::IsTorchSuppressed() {
    if (!torch_pi_) {
        torch_pi_ = __system_property_find(kTorchProp);
        if (!torch_pi_) return false;
    }
    uint32_t serial = __system_property_serial(torch_pi_);
    if (serial != torch_serial_) {
        torch_serial_ = serial;
        bool on = false;
        __system_property_read_callback(
                torch_pi_,
                [](void* cookie, const char*, const char* value, uint32_t) {
                    *static_cast<bool*>(cookie) = value[0] == '1';
                },
                &on);
        if (!on && torch_on_) torch_off_ns_ = NowNs();
        torch_on_ = on;
    }
    return torch_on_ || NowNs() - torch_off_ns_ < kTorchHoldoffNs;
}

}  // namespace qsh_wrapper
}  // namespace implementation
}  // namespace subhal
}  // namespace V2_1
}  // namespace sensors
}  // namespace hardware
}  // namespace android

ISensorsSubHal* sensorsHalGetSubHal_2_1(uint32_t* version) {
    static auto* sub_hal = new ::android::hardware::sensors::V2_1::subhal::implementation::
            qsh_wrapper::SensorsSubHal();
    *version = SUB_HAL_2_1_VERSION;
    return sub_hal;
}
