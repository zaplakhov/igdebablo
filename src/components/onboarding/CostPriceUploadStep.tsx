"use client"

import * as React from "react"
import { Upload, FileSpreadsheet, CheckCircle2, Loader2, Download } from "lucide-react"
import { api } from "@/lib/api"
import { useToast } from "@/hooks/use-toast"
import { Button } from "@/components/ui/button"
import { cn } from "@/lib/utils"

interface CostPriceUploadStepProps {
    onUploaded: () => void
    isUploaded: boolean
}

export function CostPriceUploadStep({ onUploaded, isUploaded }: CostPriceUploadStepProps) {
    const { toast } = useToast()
    const [isDragOver, setIsDragOver] = React.useState(false)
    const [isUploading, setIsUploading] = React.useState(false)
    const [uploadedFile, setUploadedFile] = React.useState<{
        name: string
        recordsImported: number
    } | null>(null)
    const fileInputRef = React.useRef<HTMLInputElement>(null)

    const handleDragOver = (e: React.DragEvent) => {
        e.preventDefault()
        setIsDragOver(true)
    }

    const handleDragLeave = (e: React.DragEvent) => {
        e.preventDefault()
        setIsDragOver(false)
    }

    const handleDrop = async (e: React.DragEvent) => {
        e.preventDefault()
        setIsDragOver(false)

        const files = e.dataTransfer.files
        if (files.length > 0) {
            await handleFileUpload(files[0])
        }
    }

    const handleFileSelect = async (e: React.ChangeEvent<HTMLInputElement>) => {
        const files = e.target.files
        if (files && files.length > 0) {
            await handleFileUpload(files[0])
        }
    }

    const handleFileUpload = async (file: File) => {
        // Проверяем расширение файла
        const validExtensions = ['.csv', '.xlsx', '.xls']
        const fileExtension = file.name.toLowerCase().slice(file.name.lastIndexOf('.'))

        if (!validExtensions.includes(fileExtension)) {
            toast({
                title: "Неверный формат файла",
                description: "Пожалуйста, загрузите файл в формате CSV или Excel",
                variant: "destructive",
            })
            return
        }

        setIsUploading(true)
        try {
            const result = await api.costPrices.uploadCSV(file)

            // Пересчитываем продажи
            try {
                await api.costPrices.recalculateSales()
            } catch (recalcError) {
                console.warn("Ошибка пересчета:", recalcError)
            }

            setUploadedFile({
                name: file.name,
                recordsImported: result.records_imported,
            })

            toast({
                title: "Файл загружен!",
                description: `Загружено ${result.records_imported} записей себестоимости`,
            })

            onUploaded()
        } catch (error: any) {
            toast({
                title: "Ошибка загрузки",
                description: error.message || "Не удалось загрузить файл",
                variant: "destructive",
            })
        } finally {
            setIsUploading(false)
        }
    }

    // Если файл уже загружен
    if (uploadedFile || isUploaded) {
        return (
            <div className="space-y-6">
                <div className="text-center">
                    <div className="inline-flex items-center justify-center w-16 h-16 rounded-full bg-green-100 dark:bg-green-900/30 mb-4">
                        <CheckCircle2 className="h-8 w-8 text-green-600 dark:text-green-400" />
                    </div>
                    <h3 className="text-lg font-semibold">Себестоимость загружена!</h3>
                    <p className="text-muted-foreground mt-1">
                        Теперь вы сможете видеть точную прибыль по товарам
                    </p>
                </div>

                {uploadedFile && (
                    <div className="bg-green-50 dark:bg-green-900/20 border border-green-200 dark:border-green-800 rounded-lg p-4">
                        <div className="flex items-center gap-3">
                            <FileSpreadsheet className="h-5 w-5 text-green-600 dark:text-green-400" />
                            <div className="flex-1">
                                <p className="font-medium">{uploadedFile.name}</p>
                                <p className="text-sm text-muted-foreground">
                                    {uploadedFile.recordsImported} записей загружено
                                </p>
                            </div>
                            <CheckCircle2 className="h-5 w-5 text-green-600 dark:text-green-400" />
                        </div>
                    </div>
                )}

                <Button
                    variant="outline"
                    className="w-full"
                    onClick={() => {
                        setUploadedFile(null)
                        if (fileInputRef.current) {
                            fileInputRef.current.value = ""
                        }
                    }}
                >
                    Загрузить другой файл
                </Button>
            </div>
        )
    }

    return (
        <div className="space-y-6">
            <div className="text-center">
                <div className="inline-flex items-center justify-center w-16 h-16 rounded-full bg-primary/10 mb-4">
                    <FileSpreadsheet className="h-8 w-8 text-primary" />
                </div>
                <h3 className="text-lg font-semibold">Загрузите себестоимость</h3>
                <p className="text-muted-foreground mt-1">
                    Для расчёта точной прибыли загрузите файл с себестоимостью товаров
                </p>
            </div>

            {/* Drop zone */}
            <div
                onDragOver={handleDragOver}
                onDragLeave={handleDragLeave}
                onDrop={handleDrop}
                onClick={() => fileInputRef.current?.click()}
                className={cn(
                    "border-2 border-dashed rounded-lg p-8 text-center cursor-pointer transition-colors",
                    isDragOver
                        ? "border-primary bg-primary/5"
                        : "border-muted-foreground/25 hover:border-primary hover:bg-primary/5",
                    isUploading && "pointer-events-none opacity-50"
                )}
            >
                <input
                    ref={fileInputRef}
                    type="file"
                    accept=".csv,.xlsx,.xls"
                    onChange={handleFileSelect}
                    className="hidden"
                />

                {isUploading ? (
                    <div className="flex flex-col items-center gap-2">
                        <Loader2 className="h-10 w-10 text-primary animate-spin" />
                        <p className="text-sm font-medium">Загрузка файла...</p>
                    </div>
                ) : (
                    <div className="flex flex-col items-center gap-2">
                        <Upload className="h-10 w-10 text-muted-foreground" />
                        <p className="text-sm font-medium">
                            Перетащите файл сюда или нажмите для выбора
                        </p>
                        <p className="text-xs text-muted-foreground">
                            Поддерживаются форматы: CSV, Excel (.xlsx, .xls)
                        </p>
                    </div>
                )}
            </div>

            {/* Формат файла */}
            <div className="bg-muted/50 rounded-lg p-4 space-y-3">
                <h4 className="text-sm font-medium">Формат файла</h4>
                <p className="text-xs text-muted-foreground">
                    Файл должен содержать колонки: <code className="bg-muted px-1 rounded">SKU</code> (артикул) и <code className="bg-muted px-1 rounded">cost_price</code> (себестоимость)
                </p>
                <div className="text-xs font-mono bg-background rounded-md p-2 border">
                    sku,cost_price<br />
                    123456,150.00<br />
                    789012,220.50
                </div>
            </div>
        </div>
    )
}
