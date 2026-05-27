allprojects {
    repositories {
        google()
        mavenCentral()
    }
}

val newBuildDir: Directory =
    rootProject.layout.buildDirectory
        .dir("../../build")
        .get()
rootProject.layout.buildDirectory.value(newBuildDir)

subprojects {
    val newSubprojectBuildDir: Directory = newBuildDir.dir(project.name)
    project.layout.buildDirectory.value(newSubprojectBuildDir)
}
subprojects {
    project.evaluationDependsOn(":app")
}

subprojects {
    val configureNamespace = {
        val androidExtension = extensions.findByName("android")
        if (androidExtension != null) {
            val getNamespaceMethod = androidExtension.javaClass.methods.firstOrNull { it.name == "getNamespace" }
            val currentNamespace = getNamespaceMethod?.invoke(androidExtension) as? String
            if (currentNamespace.isNullOrEmpty()) {
                val manifestFile = file("src/main/AndroidManifest.xml")
                if (manifestFile.exists()) {
                    val manifestContent = manifestFile.readText()
                    val packageMatch = Regex("""package="([^"]+)"""").find(manifestContent)
                    if (packageMatch != null) {
                        val packageName = packageMatch.groupValues[1]
                        val setNamespaceMethod = androidExtension.javaClass.methods.firstOrNull { 
                            it.name == "setNamespace" && it.parameterTypes.size == 1 && it.parameterTypes[0] == String::class.java 
                        }
                        if (setNamespaceMethod != null) {
                            setNamespaceMethod.invoke(androidExtension, packageName)
                            logger.quiet("Auto-set namespace for plugin ${project.name} to $packageName")
                        }
                    }
                }
            }
        }
    }

    if (state.executed) {
        configureNamespace()
    } else {
        afterEvaluate {
            configureNamespace()
        }
    }
}

tasks.register<Delete>("clean") {
    delete(rootProject.layout.buildDirectory)
}
