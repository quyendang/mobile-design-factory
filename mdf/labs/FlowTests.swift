import XCTest

final class FlowTests: XCTestCase {
    @MainActor func testMainFlow() throws {
        continueAfterFailure = false
        let app = XCUIApplication()
        app.launchArguments = ["-AppleLanguages","(MDF_LANGUAGE)","-AppleLocale","MDF_LOCALE"]
        app.launch()
        let route = ["MDF_ROOT"] + MDF_TARGETS
        let titles = try JSONDecoder().decode([String].self, from: XCTUnwrap(Data(base64Encoded: "MDF_TITLES")))
        let path = MDF_PATH
        let savedItem = "MDF_SAVED_ITEM"
        for (position,target) in route.enumerated() {
            let heading = app.navigationBars[titles[position]]
            XCTAssertTrue(heading.waitForExistence(timeout: 8))
            XCTAssertTrue(heading.frame.intersects(app.frame), "Unexpected screen " + target)
            if position == route.count - 1 && !savedItem.isEmpty {
                let item = app.descendants(matching: .any)["route." + savedItem]
                XCTAssertTrue(item.waitForExistence(timeout: 5))
            }
            let attachment = XCTAttachment(data: XCUIScreen.main.screenshot().pngRepresentation,
                                          uniformTypeIdentifier: "public.png")
            attachment.name = "MDFShot-" + String(position) + "-" + target
            attachment.lifetime = .keepAlways
            add(attachment)
            if position < path.count {
                let element = app.descendants(matching: .any)["choice." + String(path[position])]
                for _ in 0..<5 {
                    if element.exists && element.isHittable { break }
                    app.swipeUp()
                }
                XCTAssertTrue(element.isHittable)
                element.tap()
            }
        }
        let reset = app.buttons["reset"]
        XCTAssertTrue(reset.waitForExistence(timeout: 8))
        for _ in 0..<4 {
            if reset.isHittable { break }
            app.swipeUp()
        }
        reset.tap()
        XCTAssertTrue(app.navigationBars[titles[0]].waitForExistence(timeout: 8))
        XCTAssertTrue(reset.waitForNonExistence(timeout: 5))
        if !savedItem.isEmpty {
            app.buttons["collection"].tap()
            let item = app.descendants(matching: .any)["route." + savedItem]
            XCTAssertTrue(item.waitForExistence(timeout: 5))
            reset.tap()
        }
        let chart = app.buttons["chart.visibility"]
        if chart.exists {
            let original = chart.label
            chart.tap()
            XCTAssertNotEqual(chart.label, original)
            chart.tap()
            XCTAssertEqual(chart.label, original)
        }
    }
}
