import unittest

import hooks_support  # noqa: F401
from atelier_hooks.device_names import check_device_names

UDID = "8C2F1B7E-5D0A-4E7B-9C55-0A1B2C3D4E5F"


class BootedSimulatorTests(unittest.TestCase):
    def test_denies_simctl_with_booted_as_the_device(self):
        for command in [
            "xcrun simctl install booted build/Demo.app",
            "xcrun simctl launch booted com.example.demo",
            "xcrun simctl launch --console-pty booted com.example.demo",
            "xcrun simctl io booted screenshot shot.png",
            "xcrun simctl shutdown booted",
            "xcrun simctl status_bar booted override --time 9:41",
            "xcrun simctl --set /tmp/devices erase booted",
            "xcrun --sdk iphonesimulator simctl openurl booted https://example.com",
            "xcrun -sdk iphonesimulator simctl boot booted",
            "/usr/bin/xcrun simctl terminate booted com.example.demo",
            "simctl uninstall booted com.example.demo",
            "cd repositories/demo && xcrun simctl install booted build/Demo.app",
            "sudo xcrun simctl erase booted",
            "bash -c 'xcrun simctl install booted build/Demo.app'",
            "xcrun simctl install 'booted' build/Demo.app",
            "xcrun simctl pbsync {} booted".format(UDID),
            "xcrun simctl erase {} booted".format(UDID),
            "xcrun simctl spawn booted log stream",
            "xcrun simctl spawn -s booted ls",
            "simctl spawn -s booted ls",
            "xcrun simctl launch -a arm64 booted com.example.demo",
            "xcrun simctl spawn -a arm64 booted ls",
        ]:
            with self.subTest(command=command):
                decision = check_device_names(command)

                self.assertIsNotNone(decision)
                self.assertEqual(decision.action, "deny")
                self.assertIn("UDID", decision.reason)
                self.assertIn("atelier-device", decision.reason)

    def test_allows_simctl_with_a_named_device_or_with_no_device(self):
        for command in [
            "xcrun simctl install {} build/Demo.app".format(UDID),
            "xcrun simctl list devices booted",
            "xcrun simctl list devices booted --json",
            "xcrun simctl list",
            "xcrun simctl help boot",
            "xcrun simctl io {} screenshot /tmp/booted/shot.png".format(UDID),
            "xcrun simctl io {} screenshot booted.png".format(UDID),
            "xcrun simctl spawn {} echo booted".format(UDID),
            "xcrun simctl push {} com.example.demo booted".format(UDID),
            "xcrun simctl launch {} com.example.demo booted".format(UDID),
            "xcrun simctl bootstatus {} -b".format(UDID),
            "xcrun simctl spawn -a arm64 {} echo booted".format(UDID),
            "xcrun --sdk booted simctl list",
            "git commit -m 'never use simctl install booted'",
            "echo xcrun simctl install booted build/Demo.app",
            "grep -rn 'simctl boot booted' skills",
            "xcrun simctl",
            "xcrun xcodebuild -version",
        ]:
            with self.subTest(command=command):
                self.assertIsNone(check_device_names(command))

    def test_denies_booted_in_a_command_that_it_cannot_parse(self):
        decision = check_device_names("xcrun simctl install booted 'unclosed")

        self.assertEqual(decision.action, "deny")

    def test_allows_a_command_that_it_cannot_parse_with_a_named_device(self):
        for command in [
            "xcrun simctl install {} 'unclosed".format(UDID),
            "xcrun simctl list devices booted 'unclosed",
            "echo 'simctl boot booted",
        ]:
            with self.subTest(command=command):
                self.assertIsNone(check_device_names(command))


class ConnectedTestsTests(unittest.TestCase):
    def test_asks_before_connected_tests_that_name_no_device(self):
        for command in [
            "./gradlew connectedDebugAndroidTest",
            "./gradlew :app:connectedDebugAndroidTest --stacktrace",
            "./gradlew connectedAndroidTest",
            "gradle app:connectedStagingDebugAndroidTest",
            "cd repositories/demo && ./gradlew connectedDebugAndroidTest",
            "bash -c './gradlew connectedDebugAndroidTest'",
            "JAVA_HOME=/opt/jdk ./gradlew connectedDebugAndroidTest",
            "ANDROID_SERIAL= ./gradlew connectedDebugAndroidTest",
            'ANDROID_SERIAL="" ./gradlew connectedDebugAndroidTest',
            "ANDROID_SERIAL='' ./gradlew connectedDebugAndroidTest",
            "./gradlew connectedCheck",
            "./gradlew :app:connectedCheck",
            "bash ./gradlew connectedDebugAndroidTest",
            "sh gradlew connectedDebugAndroidTest",
            "bash -e ./gradlew :app:connectedCheck",
            "./gradlew -x lint connectedDebugAndroidTest",
            "./gradlew connectedDebugAndroidTest -x connectedStagingAndroidTest",
            "./gradlew -Pflavor=linux connectedDebugAndroidTest",
            "./gradlew -PdisablePreDex connectedDebugAndroidTest",
            "./gradlew -- connectedDebugAndroidTest",
        ]:
            with self.subTest(command=command):
                decision = check_device_names(command)

                self.assertIsNotNone(decision)
                self.assertEqual(decision.action, "ask")
                self.assertIn("ANDROID_SERIAL", decision.reason)

    def test_allows_connected_tests_on_a_named_device_and_other_gradle_tasks(self):
        for command in [
            "ANDROID_SERIAL=emulator-5554 ./gradlew connectedDebugAndroidTest",
            "export ANDROID_SERIAL=emulator-5554 && ./gradlew :app:connectedDebugAndroidTest",
            "env ANDROID_SERIAL=emulator-5554 ./gradlew connectedDebugAndroidTest",
            'ANDROID_SERIAL="$SERIAL" ./gradlew connectedDebugAndroidTest',
            "ANDROID_SERIAL='emulator-5554' ./gradlew connectedCheck",
            "ANDROID_SERIAL=emulator-5554 bash ./gradlew connectedDebugAndroidTest",
            "./gradlew connectedDebugAndroidTest --dry-run",
            "./gradlew -m connectedDebugAndroidTest",
            "./gradlew assembleDebug -x connectedDebugAndroidTest",
            "./gradlew assembleDebug --exclude-task connectedDebugAndroidTest",
            "./gradlew help --task connectedDebugAndroidTest",
            "bash ./gradlew testDebugUnitTest",
            "bash scripts/run.sh connectedDebugAndroidTest",
            "./gradlew check",
            "./gradlew testDebugUnitTest",
            "./gradlew :app:assembleDebugAndroidTest",
            "./gradlew tasks --all | grep connectedDebugAndroidTest",
            "echo ./gradlew connectedDebugAndroidTest",
            "git commit -m 'Run connectedDebugAndroidTest in CI'",
        ]:
            with self.subTest(command=command):
                self.assertIsNone(check_device_names(command))

    def test_a_booted_simulator_wins_over_the_question(self):
        decision = check_device_names("xcrun simctl boot booted; ./gradlew connectedDebugAndroidTest")

        self.assertEqual(decision.action, "deny")


if __name__ == "__main__":
    unittest.main()
