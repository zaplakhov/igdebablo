/**
 * Feature Flags System для Frontend (Next.js)
 *
 * Позволяет постепенно внедрять новые архитектурные решения
 * с возможностью мгновенного rollback без redeploy.
 */

export enum FeatureFlagName {
  WB_ADAPTER_V2 = "wb_adapter_v2",
  SYNC_IDEMPOTENT_V2 = "sync_idempotent_v2",
  ENDPOINT_SERVICE_V2 = "endpoint_service_v2",
}

export interface FeatureFlagConfig {
  name: FeatureFlagName;
  enabled: boolean;
  rolloutPercentage: number;
  description: string;
}

/**
 * Конфигурация feature flags из переменных окружения
 * (Next.js: process.env.NEXT_PUBLIC_*)
 */
const getFeatureFlagConfig = (flagName: FeatureFlagName): FeatureFlagConfig => {
  const configs: Record<FeatureFlagName, FeatureFlagConfig> = {
    [FeatureFlagName.WB_ADAPTER_V2]: {
      name: FeatureFlagName.WB_ADAPTER_V2,
      enabled:
        process.env.NEXT_PUBLIC_WB_ADAPTER_V2_ENABLED === "true" ||
        (parseInt(process.env.NEXT_PUBLIC_WB_ADAPTER_V2_ROLLOUT_PERCENT || "0", 10) >
          0 &&
          Math.random() * 100 <
            parseInt(
              process.env.NEXT_PUBLIC_WB_ADAPTER_V2_ROLLOUT_PERCENT || "0",
              10,
            )),
      rolloutPercentage: parseInt(
        process.env.NEXT_PUBLIC_WB_ADAPTER_V2_ROLLOUT_PERCENT || "0",
        10,
      ),
      description:
        "Новый WildberriesAdapter с retry/backoff/rate-limit и анти-коррупционным слоем",
    },
    [FeatureFlagName.SYNC_IDEMPOTENT_V2]: {
      name: FeatureFlagName.SYNC_IDEMPOTENT_V2,
      enabled:
        process.env.NEXT_PUBLIC_SYNC_IDEMPOTENT_V2_ENABLED === "true" ||
        (parseInt(
          process.env.NEXT_PUBLIC_SYNC_IDEMPOTENT_V2_ROLLOUT_PERCENT || "0",
          10,
        ) > 0 &&
          Math.random() * 100 <
            parseInt(
              process.env.NEXT_PUBLIC_SYNC_IDEMPOTENT_V2_ROLLOUT_PERCENT ||
                "0",
              10,
            )),
      rolloutPercentage: parseInt(
        process.env.NEXT_PUBLIC_SYNC_IDEMPOTENT_V2_ROLLOUT_PERCENT || "0",
        10,
      ),
      description:
        "Идемпотентность sync-задач и distributed lock для безопасных retry",
    },
    [FeatureFlagName.ENDPOINT_SERVICE_V2]: {
      name: FeatureFlagName.ENDPOINT_SERVICE_V2,
      enabled:
        process.env.NEXT_PUBLIC_ENDPOINT_SERVICE_V2_ENABLED === "true" ||
        (parseInt(
          process.env.NEXT_PUBLIC_ENDPOINT_SERVICE_V2_ROLLOUT_PERCENT || "0",
          10,
        ) > 0 &&
          Math.random() * 100 <
            parseInt(
              process.env.NEXT_PUBLIC_ENDPOINT_SERVICE_V2_ROLLOUT_PERCENT ||
                "0",
              10,
            )),
      rolloutPercentage: parseInt(
        process.env.NEXT_PUBLIC_ENDPOINT_SERVICE_V2_ROLLOUT_PERCENT || "0",
        10,
      ),
      description:
        "Новые endpoint с сервисным слоем (transport orchestration)",
    },
  };

  return configs[flagName];
};

/**
 * Проверяет, включен ли feature flag
 *
 * @param flagName - Имя флага
 * @returns true если флаг включен, иначе false
 */
export const isFeatureEnabled = (flagName: FeatureFlagName): boolean => {
  const config = getFeatureFlagConfig(flagName);
  return config.enabled;
};

/**
 * Возвращает процент rollout для флага
 *
 * @param flagName - Имя флага
 * @returns Процент rollout (0-100)
 */
export const getFeatureRolloutPercentage = (
  flagName: FeatureFlagName,
): number => {
  const config = getFeatureFlagConfig(flagName);
  return config.rolloutPercentage;
};

/**
 * Возвращает список всех feature flags и их состояние
 *
 * @returns Массив конфигураций всех флагов
 */
export const getAllFeatureFlags = (): FeatureFlagConfig[] => {
  return Object.values(FeatureFlagName).map((flagName) =>
    getFeatureFlagConfig(flagName),
  );
};

/**
 * Хук для использования feature flags в React компонентах
 *
 * @returns Объект с функциями для работы с feature flags
 */
export const useFeatureFlags = () => {
  return {
    isEnabled: isFeatureEnabled,
    getRolloutPercentage: getFeatureRolloutPercentage,
    getAllFlags: getAllFeatureFlags,
  };
};

/**
 * Декоратор для выполнения кода в зависимости от флага
 *
 * @param flagName - Имя флага
 * @param newPath - Функция для нового пути (если флаг включен)
 * @param legacyPath - Функция для старого пути (если флаг выключен)
 * @returns Результат выполнения соответствующей функции
 */
export const executeWithFeatureFlag = async <T>(
  flagName: FeatureFlagName,
  newPath: () => Promise<T>,
  legacyPath: () => Promise<T>,
): Promise<T> => {
  const enabled = isFeatureEnabled(flagName);

  if (enabled) {
    console.log(
      `[Feature Flag] ${flagName} is ENABLED, using new path (${getFeatureRolloutPercentage(
        flagName,
      )}% rollout)`,
    );
    return await newPath();
  } else {
    console.log(
      `[Feature Flag] ${flagName} is DISABLED, using legacy path (${getFeatureRolloutPercentage(
        flagName,
      )}% rollout)`,
    );
    return await legacyPath();
  }
};

/**
 * Отправляет метрики использования флага на backend
 * (опционально для наблюдаемости)
 */
export const recordFeatureFlagUsage = async (
  flagName: FeatureFlagName,
  executionPath: "new" | "legacy",
  success: boolean,
  errorMessage?: string,
): Promise<void> => {
  try {
    // Отправляем метрики на backend (опционально)
    await fetch("/api/admin/features/record-usage", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        flag_name: flagName,
        execution_path: executionPath,
        success,
        error_message: errorMessage,
      }),
    });
  } catch (error) {
    console.warn("Failed to record feature flag usage:", error);
  }
};

export default {
  isFeatureEnabled,
  getFeatureRolloutPercentage,
  getAllFeatureFlags,
  useFeatureFlags,
  executeWithFeatureFlag,
  recordFeatureFlagUsage,
};
